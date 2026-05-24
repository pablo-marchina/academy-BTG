from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, scoped_session, sessionmaker

from ..config import settings

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SQLITE_PATH = _PROJECT_ROOT / settings.SQLITE_PATH
SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{SQLITE_PATH.resolve()}")

_connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    _connect_args["check_same_thread"] = False

engine = create_engine(DATABASE_URL, connect_args=_connect_args, echo=False, pool_pre_ping=True)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

Base = declarative_base()


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def init_db():
    from .models import Documento, ExtracaoCampo, MacroDiaria, Oferta, ScoreLog
    Base.metadata.create_all(bind=engine)
    _migrar_colunas(engine)


def _migrar_colunas(engine):
    import sqlalchemy as sa
    from sqlalchemy import inspect

    inspector = inspect(engine)
    migracoes = {
        "ofertas": [
            ("volume_pts", sa.Float),
            ("lastro_pts", sa.Float),
            ("issuer_presenca_pts", sa.Float),
            ("prazo_reserva_pts", sa.Float),
            ("isin", sa.String),
            ("publico_alvo", sa.String),
            ("status_ciclo", sa.String),
            ("duration_pts", sa.Float),
            ("ticker", sa.String),
            ("segmento_fii", sa.String),
            ("gestor", sa.String),
            ("administrador", sa.String),
            ("patrimonio_mm", sa.Float),
            ("dividend_yield", sa.Float),
            ("p_vp", sa.Float),
            ("preco_oferta", sa.Float),
            ("preco_tela", sa.Float),
            ("liquidez_diaria_mm", sa.Float),
            ("desconto_premio_tela_pct", sa.Float),
        ],
        "score_logs": [
            ("volume_pts", sa.Float),
            ("lastro_pts", sa.Float),
            ("issuer_presenca_pts", sa.Float),
            ("prazo_reserva_pts", sa.Float),
            ("duration_pts", sa.Float),
        ],
    }
    for tabela, colunas in migracoes.items():
        existentes = {c["name"] for c in inspector.get_columns(tabela)} if inspector.has_table(tabela) else set()
        for nome, tipo in colunas:
            if nome not in existentes:
                with engine.connect() as conn:
                    conn.execute(sa.text(f"ALTER TABLE {tabela} ADD COLUMN {nome} {tipo.__name__.upper()}"))
                    conn.commit()
