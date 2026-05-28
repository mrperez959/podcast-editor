# Podcast Auto-Editor

Aplicación web para grabar podcasts multicámara y auto-editar el contenido:
detecta quién habla, corta a la cámara correspondiente, recorta silencios y
genera el video final.

## Arquitectura

```
┌─────────────────┐      uploads      ┌──────────────────────┐
│  Frontend (web) │ ───────────────►  │  Backend (FastAPI)   │
│  React + Vite   │                   │                      │
│  - captura cam  │   ◄── EDL/video   │  app/core/           │
│  - timeline     │                   │   auto_editor.py     │
└─────────────────┘                   │   (motor de edición) │
                                       └──────────────────────┘
```

- **Decisión separada del render.** El motor produce una EDL (Edit Decision
  List): `[{start, end, camera}, ...]`. El render solo la ejecuta con FFmpeg.
  Así puedes iterar las reglas sin re-renderizar.
- **Una pista de audio por persona.** La señal de "quién habla" sale de comparar
  energía RMS por micrófono. Robusto y sin modelos pesados.

## Estructura

```
backend/
  app/
    core/auto_editor.py   # motor: audio -> EDL -> render
    api/                  # endpoints FastAPI (uploads, edl, render)
    main.py
  requirements.txt
frontend/
  src/
    components/           # UI de captura + timeline
    lib/                  # cliente API
  package.json
docs/                     # notas de diseño
samples/                  # clips de prueba
```

## Quickstart (backend)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Quickstart (frontend)

```bash
cd frontend
npm install
npm run dev
```

## Estado

- [x] Motor de auto-edición (EDL + render)
- [x] Backend FastAPI (uploads, build-edl, render)
- [ ] Frontend: captura multicámara
- [ ] Frontend: timeline editable
- [ ] Transcripción / subtítulos
- [ ] Generación de clips para redes

## Ajuste de calidad

Casi toda la calidad percibida vive en `EditRules` (en `auto_editor.py`):
`min_shot`, `speaker_hold` y `silence_thresh_db`. Graba 2-3 min, imprime la EDL
y tunea esos tres antes de tocar el resto.
