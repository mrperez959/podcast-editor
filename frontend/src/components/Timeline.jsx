// Timeline visual de la EDL. Muestra los cortes como bloques proporcionales
// y permite cambiar la cámara de cada corte (edición manual antes del render).
const COLORS = ["#3b82f6", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899"];

export default function Timeline({ edl, onChange }) {
  const total = edl.total_duration || 1;

  function setCamera(i, cam) {
    const cuts = edl.cuts.map((c, idx) =>
      idx === i ? { ...c, camera: cam } : c
    );
    onChange({ ...edl, cuts });
  }

  return (
    <div style={{ marginTop: "1.5rem" }}>
      <h3>Timeline ({edl.cuts.length} cortes)</h3>
      <div
        style={{
          display: "flex",
          width: "100%",
          height: 48,
          border: "1px solid #ddd",
          borderRadius: 6,
          overflow: "hidden",
        }}
      >
        {edl.cuts.map((c, i) => {
          const w = ((c.end - c.start) / total) * 100;
          return (
            <div
              key={i}
              title={`${c.start.toFixed(1)}s–${c.end.toFixed(1)}s · cam ${c.camera}`}
              style={{
                width: `${w}%`,
                background: COLORS[c.camera % COLORS.length],
                color: "white",
                fontSize: 11,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                borderRight: "1px solid rgba(255,255,255,0.4)",
              }}
            >
              {w > 5 ? `cam ${c.camera}` : ""}
            </div>
          );
        })}
      </div>

      <div style={{ marginTop: "0.75rem", maxHeight: 200, overflowY: "auto" }}>
        {edl.cuts.map((c, i) => (
          <div
            key={i}
            style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}
          >
            <span style={{ width: 120 }}>
              {c.start.toFixed(1)}s → {c.end.toFixed(1)}s
            </span>
            <label>
              cámara:
              <input
                type="number"
                min={0}
                value={c.camera}
                onChange={(e) => setCamera(i, parseInt(e.target.value || "0", 10))}
                style={{ width: 50, marginLeft: 4 }}
              />
            </label>
          </div>
        ))}
      </div>
    </div>
  );
}
