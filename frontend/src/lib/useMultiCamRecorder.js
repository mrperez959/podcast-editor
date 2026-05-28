// Hook para capturar múltiples cámaras/micrófonos y grabarlos por separado.
// Cada dispositivo de video se graba a su propio archivo; los micrófonos también.
import { useCallback, useRef, useState } from "react";

export function useMultiCamRecorder() {
  const [devices, setDevices] = useState({ cameras: [], mics: [] });
  const [recording, setRecording] = useState(false);
  const recordersRef = useRef([]);   // [{ kind, label, recorder, chunks }]
  const streamsRef = useRef([]);

  // Enumerar dispositivos disponibles (requiere permiso previo)
  const refreshDevices = useCallback(async () => {
    // Pedir permiso una vez para que las labels sean visibles
    const tmp = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
    tmp.getTracks().forEach((t) => t.stop());
    const all = await navigator.mediaDevices.enumerateDevices();
    setDevices({
      cameras: all.filter((d) => d.kind === "videoinput"),
      mics: all.filter((d) => d.kind === "audioinput"),
    });
  }, []);

  // Iniciar grabación: una pista de video por cámara, una de audio por mic
  const start = useCallback(async (selectedCameraIds, selectedMicIds) => {
    recordersRef.current = [];
    streamsRef.current = [];

    // Cámaras (solo video, sin audio para mantener pistas limpias)
    for (let i = 0; i < selectedCameraIds.length; i++) {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { deviceId: { exact: selectedCameraIds[i] } },
        audio: false,
      });
      const rec = new MediaRecorder(stream, { mimeType: "video/webm" });
      const entry = { kind: "camera", index: i, recorder: rec, chunks: [] };
      rec.ondataavailable = (e) => e.data.size && entry.chunks.push(e.data);
      streamsRef.current.push(stream);
      recordersRef.current.push(entry);
    }

    // Micrófonos (solo audio)
    for (let i = 0; i < selectedMicIds.length; i++) {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { deviceId: { exact: selectedMicIds[i] } },
        video: false,
      });
      const rec = new MediaRecorder(stream, { mimeType: "audio/webm" });
      const entry = { kind: "mic", index: i, recorder: rec, chunks: [] };
      rec.ondataavailable = (e) => e.data.size && entry.chunks.push(e.data);
      streamsRef.current.push(stream);
      recordersRef.current.push(entry);
    }

    // Arrancar todos lo más sincronizados posible
    recordersRef.current.forEach((e) => e.recorder.start(1000));
    setRecording(true);
  }, []);

  // Detener y devolver los blobs grabados
  const stop = useCallback(async () => {
    const results = await Promise.all(
      recordersRef.current.map(
        (e) =>
          new Promise((resolve) => {
            e.recorder.onstop = () => {
              const blob = new Blob(e.chunks, {
                type: e.kind === "camera" ? "video/webm" : "audio/webm",
              });
              resolve({ kind: e.kind, index: e.index, blob });
            };
            e.recorder.stop();
          })
      )
    );
    streamsRef.current.forEach((s) => s.getTracks().forEach((t) => t.stop()));
    setRecording(false);
    return results; // [{kind, index, blob}, ...]
  }, []);

  return { devices, recording, refreshDevices, start, stop };
}
