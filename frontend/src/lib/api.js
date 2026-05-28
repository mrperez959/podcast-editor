// Cliente mínimo de la API del backend.

const BASE = "/api";

export async function createSession() {
  const r = await fetch(`${BASE}/session`, { method: "POST" });
  if (!r.ok) throw new Error("No se pudo crear la sesión");
  return (await r.json()).session_id;
}

export async function uploadFile(sessionId, file, filename) {
  const form = new FormData();
  // Renombramos el blob para controlar el nombre en el servidor
  form.append("file", file, filename);
  const r = await fetch(`${BASE}/session/${sessionId}/upload`, {
    method: "POST",
    body: form,
  });
  if (!r.ok) throw new Error(`Fallo al subir ${filename}`);
  return r.json();
}

export async function buildEdl({ sessionId, cameras, mics, wideIndex, rules }) {
  const r = await fetch(`${BASE}/build-edl`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      cameras,
      mics,
      wide_index: wideIndex ?? null,
      rules: rules ?? null,
    }),
  });
  if (!r.ok) throw new Error("Fallo al construir la EDL");
  return r.json();
}

export async function render({ sessionId, cameras, mics, cuts }) {
  const r = await fetch(`${BASE}/render`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, cameras, mics, cuts }),
  });
  if (!r.ok) throw new Error("Fallo al renderizar");
  return r.blob(); // video/mp4
}
