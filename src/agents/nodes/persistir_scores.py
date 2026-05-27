from __future__ import annotations

import logging

from ...analytics.ciclo import inferir_status_ciclo
from ...analytics.complementos import gerar_complementos_universais, resumo_complementos
from ...analytics.derivados import derivar_oferta_db
from ...db.engine import SessionLocal, init_db
from ...db.models import Oferta, ScoreLog
from ..state import PipelineState

logger = logging.getLogger(__name__)


def node_persistir_scores(state: PipelineState) -> PipelineState:
    scores = state.get("analise", {}).get("scores", [])
    ofertas = state.get("ofertas_normalizadas", state.get("ofertas", []))
    if not scores or not ofertas:
        return state

    init_db()
    session = SessionLocal()
    try:
        for i, oferta in enumerate(ofertas):
            score = scores[i] if i < len(scores) else {}
            oferta_id = oferta.get("codigo") or oferta.get("id", "")
            if not oferta_id:
                continue

            log = ScoreLog(
                oferta_id=oferta_id,
                score_total=score.get("score_total", 0),
                score_confianca=score.get("score_confianca", 0),
                premio_curva=score.get("componentes", {}).get("premio_curva"),
                rating_pts=score.get("componentes", {}).get("rating_pts"),
                garantia_pts=score.get("componentes", {}).get("garantia_pts"),
                liquidez_pts=score.get("componentes", {}).get("liquidez_pts"),
                volume_pts=score.get("componentes", {}).get("volume_pts"),
                lastro_pts=score.get("componentes", {}).get("lastro_pts"),
                issuer_presenca_pts=score.get("componentes", {}).get("issuer_presenca_pts"),
                duration_pts=score.get("componentes", {}).get("duration_pts"),
                timing_pts=score.get("componentes", {}).get("timing_pts"),
                origem_pts=score.get("componentes", {}).get("origem_pts"),
                complexidade_pts=score.get("componentes", {}).get("complexidade_pts"),
                prazo_reserva_pts=score.get("componentes", {}).get("prazo_reserva_pts"),
                decomposicao=score.get("decomposicao"),
            )
            session.add(log)

            o = session.query(Oferta).filter(Oferta.id == oferta_id).first()
            if o:
                o.score_atratividade = score.get("score_total")
                o.score_confianca = score.get("score_confianca")
                o.taxa_cdi = oferta.get("taxa_cdi")
                o.taxa_ipca = oferta.get("taxa_ipca")
                o.taxa_pre = oferta.get("taxa_pre")
                o.spread_curva_bps = oferta.get("spread_bps")
                o.taxa_liquida = oferta.get("taxa_liquida")
                o.cluster_peers = oferta.get("cluster")
                o.volume_pts = score.get("componentes", {}).get("volume_pts")
                o.lastro_pts = score.get("componentes", {}).get("lastro_pts")
                o.issuer_presenca_pts = score.get("componentes", {}).get("issuer_presenca_pts")
                o.prazo_reserva_pts = score.get("componentes", {}).get("prazo_reserva_pts")
                o.duration_pts = score.get("componentes", {}).get("duration_pts")
                o.isin = oferta.get("isin") or oferta.get("metadata", {}).get("isin")
                o.publico_alvo = oferta.get("publico_alvo") or oferta.get("metadata", {}).get("publico_alvo")
                meta = oferta.get("metadata", {}) or {}
                o.status_ciclo = inferir_status_ciclo({**oferta, "metadata": meta, "status_ciclo": o.status_ciclo})
                o.ticker = oferta.get("ticker") or meta.get("ticker") or o.ticker
                o.segmento_fii = oferta.get("segmento_fii") or meta.get("segmento_fii") or meta.get("segmento") or o.segmento_fii
                o.gestor = oferta.get("gestor") or meta.get("gestor") or o.gestor
                o.administrador = oferta.get("administrador") or meta.get("administrador") or o.administrador
                o.patrimonio_mm = oferta.get("patrimonio_mm") or meta.get("patrimonio_mm") or o.patrimonio_mm
                o.dividend_yield = oferta.get("dividend_yield") or meta.get("dividend_yield") or meta.get("dy") or o.dividend_yield
                o.p_vp = oferta.get("p_vp") or meta.get("p_vp") or meta.get("pvp") or o.p_vp
                o.preco_oferta = oferta.get("preco_oferta") or meta.get("preco_oferta") or o.preco_oferta
                o.preco_tela = oferta.get("preco_tela") or meta.get("preco_tela") or meta.get("preco_mercado") or o.preco_tela
                o.liquidez_diaria_mm = oferta.get("liquidez_diaria_mm") or meta.get("liquidez_diaria_mm") or meta.get("liquidez_mm") or o.liquidez_diaria_mm
                o.desconto_premio_tela_pct = (
                    oferta.get("desconto_premio_tela_pct")
                    or meta.get("desconto_premio_tela_pct")
                    or o.desconto_premio_tela_pct
                )
                derivar_oferta_db(o, state.get("macro", {}))

        session.flush()
        ofertas_db = session.query(Oferta).all()
        for oferta_db in ofertas_db:
            derivar_oferta_db(oferta_db, state.get("macro", {}))
        gerar_complementos_universais(ofertas_db, state.get("macro", {}))
        state.setdefault("analise", {})["complementos"] = resumo_complementos(ofertas_db)
        session.commit()

        sem_comp = sum(1 for o in ofertas_db if not (isinstance(o.metadata_json, dict) and o.metadata_json.get("tem_complemento")))
        if sem_comp:
            logger.warning(f"[Persistir] {sem_comp} ofertas ficaram sem complementos apos geracao")

        logger.info(f"[Persistir] {len(scores)} scores persistidos")
    except Exception as e:
        session.rollback()
        logger.error(f"[Persistir] Erro nos scores: {e}")
    finally:
        session.close()

    return state
