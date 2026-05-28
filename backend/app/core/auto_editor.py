"""
Motor de auto-edición multicámara para podcast.

Idea central:
  - Cada persona tiene UNA pista de audio (su micrófono) y UNA cámara.
  - Analizamos energía por pista -> sabemos quién habla en cada instante.
  - Aplicamos reglas (histéresis, mínimo por plano, plano wide en solapes).
  - Producimos una EDL (lista de cortes) y la renderizamos con FFmpeg.

Dependencias:
  pip install numpy soundfile
  (ffmpeg debe estar instalado en el sistema)

Uso:
  editor = AutoEditor(
      cameras=["cam_ana.mp4", "cam_luis.mp4", "cam_wide.mp4"],
      mics=["mic_ana.wav", "mic_luis.wav"],     # mismo orden que las cámaras de cada persona
      wide_index=2,                              # cámara de plano general
  )
  edl = editor.build_edl()
  editor.render(edl, "podcast_final.mp4")
"""

import subprocess
import numpy as np
import soundfile as sf
from dataclasses import dataclass


# ----------------------------- Parámetros -----------------------------

@dataclass
class EditRules:
    frame_dur: float = 0.1          # resolución del análisis (s)
    min_shot: float = 2.5           # mínimo que permanece un plano (s)
    speaker_hold: float = 0.5       # cuánto debe hablar alguien para cortarle a él (s)
    silence_thresh_db: float = -45  # por debajo de esto = silencio
    overlap_ratio: float = 0.6      # si 2do hablante > 60% del 1ro -> solape -> wide
    trim_silence_over: float = 1.5  # silencios más largos que esto se recortan
    keep_silence: float = 0.4       # cuánto silencio dejar al recortar (s)


@dataclass
class Cut:
    start: float
    end: float
    camera: int


# ----------------------------- Motor -----------------------------

class AutoEditor:
    def __init__(self, cameras, mics, wide_index=None, rules=EditRules()):
        self.cameras = cameras          # rutas de video, una por persona (+ wide)
        self.mics = mics                # rutas de audio, una por persona
        self.wide_index = wide_index    # índice de cámara para plano general
        self.r = rules

    # ---- 1. Energía por pista (RMS en dB, por frame) ----
    def _rms_db_per_track(self):
        tracks = []
        sr_ref = None
        for path in self.mics:
            data, sr = sf.read(path)
            if data.ndim > 1:
                data = data.mean(axis=1)        # a mono
            sr_ref = sr_ref or sr
            win = int(self.r.frame_dur * sr)
            n = len(data) // win
            data = data[: n * win].reshape(n, win)
            rms = np.sqrt((data ** 2).mean(axis=1) + 1e-12)
            db = 20 * np.log10(rms + 1e-12)
            tracks.append(db)
        # igualar longitudes
        L = min(len(t) for t in tracks)
        return np.stack([t[:L] for t in tracks], axis=0), sr_ref  # shape: (n_mics, n_frames)

    # ---- 2. Decidir cámara por frame ----
    def _decide_cameras(self, db):
        n_mics, n_frames = db.shape
        active = db > self.r.silence_thresh_db          # (n_mics, n_frames) bool
        decision = np.full(n_frames, -1)                # -1 = silencio

        hold_frames = int(self.r.speaker_hold / self.r.frame_dur)
        current = -1
        candidate, cand_count = -1, 0

        for f in range(n_frames):
            energies = db[:, f].copy()
            energies[~active[:, f]] = -np.inf
            speakers = np.where(active[:, f])[0]

            if len(speakers) == 0:
                target = -1                              # silencio
            elif len(speakers) >= 2:
                # ¿solape real? comparar top-2 energías
                top = np.sort(db[speakers, f])[::-1]
                if len(top) >= 2 and (top[1] - top[0]) > -6 and self.wide_index is not None:
                    target = self.wide_index             # plano general
                else:
                    target = int(np.argmax(energies))
            else:
                target = int(speakers[0])

            # histéresis: el target debe sostenerse antes de cortar
            if target == current:
                candidate, cand_count = current, 0
            else:
                if target == candidate:
                    cand_count += 1
                else:
                    candidate, cand_count = target, 1
                if cand_count >= hold_frames:
                    current = candidate
            decision[f] = current if current != -1 else (target if target != -1 else current)

        # rellenar silencios con el último plano activo
        last = self.wide_index if self.wide_index is not None else 0
        for f in range(n_frames):
            if decision[f] == -1:
                decision[f] = last
            else:
                last = decision[f]
        return decision

    # ---- 3. Aplicar mínimo por plano y convertir a cortes ----
    def _to_segments(self, decision):
        """Convierte el array por-frame en segmentos [start_frame, end_frame, cam]."""
        segs = []
        s = 0
        for f in range(1, len(decision) + 1):
            if f == len(decision) or decision[f] != decision[s]:
                segs.append([s, f, int(decision[s])])
                s = f
        return segs

    def _smooth_to_cuts(self, decision):
        min_frames = max(1, int(self.r.min_shot / self.r.frame_dur))

        # Pasada de suavizado: fusionar cualquier segmento más corto que min_shot
        # con su vecino anterior. Se repite hasta que no haya más fusiones
        # (cada pasada reduce el nº de segmentos, así que termina siempre).
        while True:
            segs = self._to_segments(decision)
            merged = False
            for i in range(1, len(segs)):
                start, end, _cam = segs[i]
                if (end - start) < min_frames:
                    decision[start:end] = segs[i - 1][2]   # absorber al previo
                    merged = True
                    break
            if not merged:
                break

        # Construir cortes finales en segundos
        cuts = []
        for start, end, cam in self._to_segments(decision):
            cuts.append(Cut(start * self.r.frame_dur, end * self.r.frame_dur, cam))
        return cuts

    # ---- API: construir EDL ----
    def build_edl(self):
        db, _ = self._rms_db_per_track()
        decision = self._decide_cameras(db)
        cuts = self._smooth_to_cuts(decision)
        return cuts

    # ---- 4. Render con FFmpeg ----
    def render(self, edl, output, mix_audio=True):
        """
        Genera el video final. Estrategia: por cada corte extrae el segmento
        de la cámara correspondiente, luego concatena. Audio = mezcla de mics.
        """
        import os, tempfile
        tmp = tempfile.mkdtemp()
        segments = []
        for i, cut in enumerate(edl):
            seg = os.path.join(tmp, f"seg_{i:04d}.mp4")
            subprocess.run([
                "ffmpeg", "-y", "-ss", f"{cut.start:.3f}",
                "-to", f"{cut.end:.3f}", "-i", self.cameras[cut.camera],
                "-an", "-c:v", "libx264", "-preset", "fast", seg
            ], check=True, capture_output=True)
            segments.append(seg)

        # concatenar video
        listfile = os.path.join(tmp, "list.txt")
        with open(listfile, "w") as fh:
            for s in segments:
                fh.write(f"file '{s}'\n")
        silent = os.path.join(tmp, "video_only.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", listfile, "-c", "copy", silent
        ], check=True, capture_output=True)

        # mezclar audio de todos los mics
        if mix_audio:
            inputs = []
            for m in self.mics:
                inputs += ["-i", m]
            n = len(self.mics)
            amix = os.path.join(tmp, "mix.wav")
            subprocess.run(
                ["ffmpeg", "-y", *inputs,
                 "-filter_complex", f"amix=inputs={n}:duration=longest", amix],
                check=True, capture_output=True)
            subprocess.run([
                "ffmpeg", "-y", "-i", silent, "-i", amix,
                "-c:v", "copy", "-c:a", "aac", "-shortest", output
            ], check=True, capture_output=True)
        else:
            os.rename(silent, output)

        print(f"Render listo: {output}  ({len(edl)} cortes)")
        return output


# ----------------------------- Demo -----------------------------
if __name__ == "__main__":
    # Ejemplo de uso (sustituye por tus archivos reales):
    editor = AutoEditor(
        cameras=["cam_ana.mp4", "cam_luis.mp4", "cam_wide.mp4"],
        mics=["mic_ana.wav", "mic_luis.wav"],
        wide_index=2,
    )
    edl = editor.build_edl()
    for c in edl:
        print(f"{c.start:6.1f}s -> {c.end:6.1f}s  cam {c.camera}")
    # editor.render(edl, "podcast_final.mp4")
