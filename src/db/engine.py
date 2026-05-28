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

engine = create_engine(DATABASE_URL, connect_args=_connect_args, echo=settings.DB_ECHO, pool_pre_ping=settings.DB_POOL_PRE_PING)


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
    from .models import (
        AlertaCompetitivo,
        ControleAlerta,
        Documento,
        ExtracaoCampo,
        FundamentusFII,
        MacroDiaria,
        Oferta,
        PipelineRun,
        ProspectoExtracao,
        ProspectoPDF,
        ScoreLog,
    )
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
            ("cnpj", sa.String),
            ("cnpj_emissor", sa.String),
            ("cnpj_fundo", sa.String),
            ("razao_social_cnpj", sa.String),
            ("nome_fantasia", sa.String),
            ("data_emissao", sa.String),
            ("data_registro", sa.String),
            ("tipo_oferta", sa.String),
            ("garantias", sa.String),
            ("quantidade_total", sa.String),
            ("municipio", sa.String),
            ("uf", sa.String),
            ("natureza_juridica", sa.String),
            ("cnae_fiscal_descricao", sa.String),
            ("situacao_cadastral", sa.String),
            ("data_inicio_atividade", sa.String),
            ("endereco", sa.String),
            ("regime_distribuicao", sa.String),
            ("mercado_negociacao", sa.String),
            ("prazo_reserva_dias", sa.Integer),
            ("destinacao_recursos", sa.String),
            ("id_requerimento", sa.String),
            ("porte", sa.String),
            ("capital_social", sa.Float),
            ("data_situacao_cadastral", sa.String),
            ("cep", sa.String),
            ("especie", sa.String),
            ("forma", sa.String),
            ("prazo_dias", sa.String),
            ("staleness_score", sa.Float),
            ("consistency_score", sa.Float),
            ("completeness_score", sa.Float),
        ],
        "score_logs": [
            ("volume_pts", sa.Float),
            ("lastro_pts", sa.Float),
            ("issuer_presenca_pts", sa.Float),
            ("prazo_reserva_pts", sa.Float),
            ("duration_pts", sa.Float),
        ],
        "macro_diaria": [
            ("di_overnight", sa.Float),
            ("inpc_12m", sa.Float),
            ("igp_di_12m", sa.Float),
            ("ipc_fipe", sa.Float),
            ("selic_acumulada_12m", sa.Float),
            ("producao_industrial", sa.Float),
            ("taxa_desemprego", sa.Float),
            ("divida_liquida_sgp", sa.Float),
            ("resultado_primario", sa.Float),
            ("controle_credito", sa.Float),
        ],
    }
    for tabela, colunas in migracoes.items():
        existentes = {c["name"] for c in inspector.get_columns(tabela)} if inspector.has_table(tabela) else set()
        for nome, tipo in colunas:
            if nome not in existentes:
                with engine.connect() as conn:
                    conn.execute(sa.text(f"ALTER TABLE {tabela} ADD COLUMN {nome} {tipo.__name__.upper()}"))
                    conn.commit()
