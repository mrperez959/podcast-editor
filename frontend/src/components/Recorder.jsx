// App principal: flujo end-to-end de captura -> upload -> EDL -> render.
import { useState } from "react";
import { useMultiCamRecorder } from "../lib/useMultiCamRecorder";
import { createSession, uploadFile, buildEdl, render } from "../lib/api";
import Timeline from "./Timeline";

export default function Recorder() {
  const { devices, recording, refreshDevices, start, stop } = useMultiCamRecorder();
  const [selCams, setSelCams] = useState([]);
  const [selMics, setSelMics] = useState([]);
  const [status, setStatus] = useState("");
  const [edl, setEdl] = useState(null);
  const [session, setSession] = useState(null);
  const [files, setFiles] = useState(null); // {cameras:[names], mics:[names]}
  const [videoUrl, setVideoUrl] = useState(null);

  const toggle = (id, list, setList) =>
    setList(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);

  async function handleStop() {
    setStatus("Procesando grabación…");
    const blobs = await stop();

    // 1. Crear sesión y subir cada blob con nombre ordenado
    const sid = await createSession();
    const camNames = [];
    const micNames = [];
    for (const b of blobs) {
      const name =
        b.kind === "camera" ? `cam_${b.index}.webm` : `mic_${b.index}.webm`;
      await uploadFile(sid, b.blob, name);
      if (b.kind === "camera") camNames[b.index] = name;
      else micNames[b.index] = name;
    }
    setSession(sid);
    setFiles({ cameras: camNames, mics: micNames });

    // 2. Pedir la EDL (wide = última cámara, si hay 3+)
    setStatus("Analizando audio y construyendo cortes…");
    const wideIndex = camNames.length >= 3 ? camNames.length - 1 : null;
    const res = await buildEdl({
      sessionId: sid,
      cameras: camNames,
      mics: micNames,
      wideIndex,
    });
    setEdl(res);
    setStatus(`EDL lista: ${res.cuts.length} cortes, ${res.total_duration.toFixed(1)}s`);
  }

  async function handleRender() {
    setStatus("Renderizando video final…");
    const blob = await render({
      sessionId: session,
      cameras: files.cameras,
      mics: files.mics,
      cuts: edl.cuts,
    });
    setVideoUrl(URL.createObjectURL(blob));
    setStatus("¡Render listo!");
  }

  return (
    <div style={{ maxWidth: 880, margin: "2rem auto", fontFamily: "system-ui" }}>
      <h1>Podcast Auto-Editor</h1>

      <button onClick={refreshDevices}>Detectar dispositivos</button>

      <section style={{ display: "flex", gap: "2rem", marginTop: "1rem" }}>
        <div>
          <h3>Cámaras</h3>
          {devices.cameras.map((d) => (
            <label key={d.deviceId} style={{ display: "block" }}>
              <input
                type="checkbox"
                checked={selCams.includes(d.deviceId)}
                onChange={() => toggle(d.deviceId, selCams, setSelCams)}
              />
              {d.label || "Cámara"}
            </label>
          ))}
        </div>
        <div>
          <h3>Micrófonos</h3>
          {devices.mics.map((d) => (
            <label key={d.deviceId} style={{ display: "block" }}>
              <input
                type="checkbox"
                checked={selMics.includes(d.deviceId)}
                onChange={() => toggle(d.deviceId, selMics, setSelMics)}
              />
              {d.label || "Micrófono"}
            </label>
          ))}
        </div>
      </section>

      <div style={{ marginTop: "1rem" }}>
        {!recording ? (
          <button
            disabled={!selCams.length || !selMics.length}
            onClick={() => start(selCams, selMics)}
          >
            ● Grabar
          </button>
        ) : (
          <button onClick={handleStop}>■ Detener</button>
        )}
      </div>

      {status && <p style={{ color: "#555" }}>{status}</p>}

      {edl && (
        <>
          <Timeline edl={edl} onChange={setEdl} />
          <button onClick={handleRender} style={{ marginTop: "1rem" }}>
            Renderizar video final
          </button>
        </>
      )}

      {videoUrl && (
        <video src={videoUrl} controls style={{ width: "100%", marginTop: "1rem" }} />
      )}
    </div>
  );
}
