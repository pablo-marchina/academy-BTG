from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from ..db.engine import SessionLocal
from ..db.models import AlertaCompetitivo, ControleAlerta, Oferta

logger = logging.getLogger(__name__)

ALERTA_THRESHOLDS = {
    "score_minimo": 70,
    "variacao_taxa_bps": 50,
    "gap_btg_mercado_bps": 30,
    "intervalo_minutos": 30,
}

def _gerar_id() -> str:
    return str(uuid.uuid4())[:8]

def _ja_notificado(chave: str) -> bool:
    session = SessionLocal()
    try:
        existing = session.query(ControleAlerta).filter(ControleAlerta.chave == chave).first()
        if existing:
            return (datetime.utcnow() - existing.ultimo_alerta).total_seconds() < ALERTA_THRESHOLDS["intervalo_minutos"] * 60
        return False
    finally:
        session.close()

def _registrar_notificacao(chave: str) -> None:
    session = SessionLocal()
    try:
        existing = session.query(ControleAlerta).filter(ControleAlerta.chave == chave).first()
        if existing:
            existing.ultimo_alerta = datetime.utcnow()
        else:
            session.add(ControleAlerta(chave=chave, ultimo_alerta=datetime.utcnow()))
        session.commit()
    except Exception as e:
        logger.warning("Erro ao registrar controle: %s", e)
        session.rollback()
    finally:
        session.close()

def _persistir_alerta(alerta: dict) -> None:
    session = SessionLocal()
    try:
        session.add(AlertaCompetitivo(**alerta))
        session.commit()
    except Exception as e:
        logger.warning("Erro ao persistir alerta: %s", e)
        session.rollback()
    finally:
        session.close()

def detectar_novas_ofertas_sem_btg() -> List[Dict[str, Any]]:
    alertas = []
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            Oferta.score_atratividade >= ALERTA_THRESHOLDS["score_minimo"],
            Oferta.coordenador.isnot(None),
            ~Oferta.coordenador.ilike("%BTG%"),
        ).all()
        for of in ofertas:
            chave = f"nova_oferta_{of.codigo}"
            if _ja_notificado(chave):
                continue
            alerta = {
                "id": _gerar_id(),
                "tipo": "NOVA_OFERTA",
                "criticidade": "ALTA" if (of.score_atratividade or 0) >= 85 else "MEDIA",
                "mensagem": f"Nova oferta sem BTG: {of.emissor} ({of.codigo}) - Score {of.score_atratividade}",
                "oferta_id": of.id,
                "oferta_codigo": of.codigo,
                "oferta_emissor": of.emissor,
                "valor": of.score_atratividade,
                "threshold": ALERTA_THRESHOLDS["score_minimo"],
                "detalhes": {"coordenador": of.coordenador, "produto": of.produto, "taxa": of.taxa_raw},
                "timestamp": datetime.utcnow(),
                "lido": False,
                "descartado": False,
            }
            _persistir_alerta(alerta)
            _registrar_notificacao(chave)
            alertas.append(alerta)
            logger.info("Alerta NOVA_OFERTA: %s (%s)", of.codigo, of.coordenador)
    finally:
        session.close()
    return alertas

def detectar_variacao_taxa() -> List[Dict[str, Any]]:
    alertas = []
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            Oferta.spread_curva_bps.isnot(None),
            Oferta.staleness_score.isnot(None),
        ).all()
        for of in ofertas:
            if abs(of.spread_curva_bps) < ALERTA_THRESHOLDS["variacao_taxa_bps"]:
                continue
            chave = f"variacao_taxa_{of.codigo}"
            if _ja_notificado(chave):
                continue
            alerta = {
                "id": _gerar_id(),
                "tipo": "VARIACAO_TAXA",
                "criticidade": "ALTA" if abs(of.spread_curva_bps or 0) >= 100 else "MEDIA",
                "mensagem": f"Variação de taxa em {of.emissor} ({of.codigo}): {of.spread_curva_bps:.0f}bps",
                "oferta_id": of.id,
                "oferta_codigo": of.codigo,
                "oferta_emissor": of.emissor,
                "valor": of.spread_curva_bps,
                "threshold": ALERTA_THRESHOLDS["variacao_taxa_bps"],
                "detalhes": {"produto": of.produto, "taxa_raw": of.taxa_raw},
                "timestamp": datetime.utcnow(),
                "lido": False,
                "descartado": False,
            }
            _persistir_alerta(alerta)
            _registrar_notificacao(chave)
            alertas.append(alerta)
            logger.info("Alerta VARIACAO_TAXA: %s (%s bps)", of.codigo, of.spread_curva_bps)
    finally:
        session.close()
    return alertas

def detectar_gap_btg_mercado() -> List[Dict[str, Any]]:
    alertas = []
    session = SessionLocal()
    try:
        from sqlalchemy import func
        btg_medias = session.query(
            Oferta.indexador, func.avg(Oferta.spread_curva_bps)
        ).filter(
            Oferta.coordenador.ilike("%BTG%"),
            Oferta.spread_curva_bps.isnot(None),
        ).group_by(Oferta.indexador).all()

        mercado_medias = session.query(
            Oferta.indexador, func.avg(Oferta.spread_curva_bps)
        ).filter(
            ~Oferta.coordenador.ilike("%BTG%"),
            Oferta.coordenador.isnot(None),
            Oferta.spread_curva_bps.isnot(None),
        ).group_by(Oferta.indexador).all()

        btg_map = {r[0]: r[1] for r in btg_medias}
        mercado_map = {r[0]: r[1] for r in mercado_medias}

        for idx in set(list(btg_map.keys()) + list(mercado_map.keys())):
            btg = btg_map.get(idx)
            mercado = mercado_map.get(idx)
            if btg is None or mercado is None:
                continue
            gap = round(abs(btg - mercado), 2)
            if gap < ALERTA_THRESHOLDS["gap_btg_mercado_bps"]:
                continue
            chave = f"gap_btg_{idx}"
            if _ja_notificado(chave):
                continue
            alerta = {
                "id": _gerar_id(),
                "tipo": "GAP_COMPETITIVO",
                "criticidade": "ALTA" if gap >= 50 else "MEDIA",
                "mensagem": f"Gap BTG vs mercado em {idx}: {gap:.0f}bps",
                "oferta_id": None,
                "oferta_codigo": None,
                "oferta_emissor": None,
                "valor": gap,
                "threshold": ALERTA_THRESHOLDS["gap_btg_mercado_bps"],
                "detalhes": {"indexador": idx, "btg_media_bps": btg, "mercado_media_bps": mercado},
                "timestamp": datetime.utcnow(),
                "lido": False,
                "descartado": False,
            }
            _persistir_alerta(alerta)
            _registrar_notificacao(chave)
            alertas.append(alerta)
            logger.info("Alerta GAP_COMPETITIVO: %s (%s bps)", idx, gap)
    finally:
        session.close()
    return alertas

def gerar_alertas() -> List[Dict[str, Any]]:
    alertas = []
    alertas.extend(detectar_novas_ofertas_sem_btg())
    alertas.extend(detectar_variacao_taxa())
    alertas.extend(detectar_gap_btg_mercado())
    logger.info("%d alertas gerados", len(alertas))
    return alertas
