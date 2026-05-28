"""Modelos de petición/respuesta de la API."""
from pydantic import BaseModel


class EditRulesModel(BaseModel):
    frame_dur: float = 0.1
    min_shot: float = 2.5
    speaker_hold: float = 0.5
    silence_thresh_db: float = -45
    overlap_ratio: float = 0.6
    trim_silence_over: float = 1.5
    keep_silence: float = 0.4


class BuildEdlRequest(BaseModel):
    session_id: str
    cameras: list[str]          # nombres de archivo subidos (en orden)
    mics: list[str]             # nombres de archivo subidos (en orden por persona)
    wide_index: int | None = None
    rules: EditRulesModel | None = None


class CutModel(BaseModel):
    start: float
    end: float
    camera: int


class EdlResponse(BaseModel):
    session_id: str
    cuts: list[CutModel]
    total_duration: float


class RenderRequest(BaseModel):
    session_id: str
    cameras: list[str]
    mics: list[str]
    cuts: list[CutModel]        # EDL (posiblemente editada en el frontend)
