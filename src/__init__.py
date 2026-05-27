import os

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))

from src.collectors.pipeline import CollectionPipeline
from src.config import settings
from src.db.engine import SessionLocal, init_db
from src.models.raw import RawDocument, RawOffer


def build_gestor(*args, **kwargs):
    from src.agents.gestor import build_gestor as _bg
    return _bg(*args, **kwargs)


def run_pipeline(*args, **kwargs):
    from src.agents.gestor import run_pipeline as _rp
    return _rp(*args, **kwargs)


def export_metrics(*args, **kwargs):
    from src.api.metrics import export_metrics as _em
    return _em(*args, **kwargs)


__all__ = [
    "settings", "init_db", "SessionLocal",
    "RawOffer", "RawDocument",
    "CollectionPipeline",
    "run_pipeline", "build_gestor",
    "export_metrics",
]
