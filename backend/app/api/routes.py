"""Endpoints: subir archivos, construir EDL, renderizar."""
import os
import shutil
import uuid

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse

from app.core.auto_editor import AutoEditor, EditRules, Cut
from app.api.schemas import (
    BuildEdlRequest, EdlResponse, CutModel, RenderRequest,
)

router = APIRouter()

# Almacenamiento simple en disco. En producción: S3/objeto + cola de jobs.
STORAGE = os.environ.get("PODCAST_STORAGE", "/tmp/podcast_sessions")
os.makedirs(STORAGE, exist_ok=True)


def session_dir(session_id: str) -> str:
    d = os.path.join(STORAGE, session_id)
    if not os.path.isdir(d):
        raise HTTPException(404, f"Sesión desconocida: {session_id}")
    return d


@router.post("/session")
def create_session():
    """Crea una sesión vacía donde subir los feeds."""
    sid = uuid.uuid4().hex[:12]
    os.makedirs(os.path.join(STORAGE, sid), exist_ok=True)
    return {"session_id": sid}


@router.post("/session/{session_id}/upload")
async def upload_file(session_id: str, file: UploadFile = File(...)):
    """Sube un archivo (cámara o micrófono) a la sesión."""
    d = session_dir(session_id)
    dest = os.path.join(d, os.path.basename(file.filename))
    with open(dest, "wb") as fh:
        shutil.copyfileobj(file.file, fh)
    return {"filename": os.path.basename(file.filename), "saved": True}


def _build_editor(req) -> AutoEditor:
    d = session_dir(req.session_id)
    cameras = [os.path.join(d, c) for c in req.cameras]
    mics = [os.path.join(d, m) for m in req.mics]
    for p in cameras + mics:
        if not os.path.exists(p):
            raise HTTPException(400, f"Archivo no encontrado: {os.path.basename(p)}")
    rules = EditRules(**req.rules.model_dump()) if getattr(req, "rules", None) else EditRules()
    return AutoEditor(cameras=cameras, mics=mics, wide_index=req.wide_index, rules=rules)


@router.post("/build-edl", response_model=EdlResponse)
def build_edl(req: BuildEdlRequest):
    """Analiza el audio y devuelve la EDL propuesta (sin renderizar)."""
    editor = _build_editor(req)
    edl = editor.build_edl()
    cuts = [CutModel(start=c.start, end=c.end, camera=c.camera) for c in edl]
    total = cuts[-1].end if cuts else 0.0
    return EdlResponse(session_id=req.session_id, cuts=cuts, total_duration=total)


@router.post("/render")
def render(req: RenderRequest):
    """Renderiza el video final a partir de la EDL (posiblemente editada)."""
    d = session_dir(req.session_id)
    cameras = [os.path.join(d, c) for c in req.cameras]
    mics = [os.path.join(d, m) for m in req.mics]
    editor = AutoEditor(cameras=cameras, mics=mics)
    edl = [Cut(start=c.start, end=c.end, camera=c.camera) for c in req.cuts]
    out = os.path.join(d, "final.mp4")
    editor.render(edl, out)
    return FileResponse(out, media_type="video/mp4", filename="podcast_final.mp4")
