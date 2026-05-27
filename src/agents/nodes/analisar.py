from __future__ import annotations

import logging
from collections import Counter

from ...analytics import normalizacao
from ...analytics.clustering import clusterizar_ofertas
from ...analytics.derivados import derivar_oferta_dict
from ...analytics.score import calcular_score
from ..state import PipelineState

logger = logging.getLogger(__name__)


def _pre_computar_issuer_presenca(ofertas: list[dict]) -> dict[str, float]:
    emissor_counts = Counter(
        o.get("emissor", "") or "" for o in ofertas if o.get("emissor")
    )
    pts: dict[str, float] = {}
    for emissor, count in emissor_counts.items():
        if count >= 7:
            pts[emissor] = 100.0
        elif count >= 4:
            pts[emissor] = 70.0
        elif count >= 2:
            pts[emissor] = 50.0
        else:
            pts[emissor] = 20.0
    return pts


def node_analisar(state: PipelineState) -> PipelineState:
    ofertas = state.get("ofertas", [])
    macro = state.get("macro", {})
    curvas = dict(state.get("curvas", {}))
    if not curvas.get("di_pre") and macro.get("curva_di"):
        curvas["di_pre"] = macro["curva_di"]
    if not curvas.get("ntnb"):
        logger.warning("[Analista] Curva NTN-B ausente; spreads IPCA/NTN-B nao serao estimados.")

    if not ofertas:
        logger.info("[Analista] Nenhuma oferta para analisar")
        return state

    issuer_pts = _pre_computar_issuer_presenca(ofertas)

    normalizadas = []
    scores = []
    for o in ofertas:
        emissor = o.get("emissor", "") or ""
        if emissor in issuer_pts:
            o["issuer_presenca_pts"] = issuer_pts[emissor]
        o = derivar_oferta_dict(o, macro)
        norm = normalizacao.normalizar_oferta(o, curvas)
        enriquecida = derivar_oferta_dict({**o, **norm}, macro)
        normalizadas.append(enriquecida)
        score = calcular_score(enriquecida, norm, macro)
        scores.append(score)

    clusterizadas = clusterizar_ofertas(normalizadas, eps=0.6, min_samples=2)

    state["ofertas_normalizadas"] = clusterizadas
    state["analise"]["scores"] = scores
    state["analise"]["clusters"] = [
        {"cluster": c.get("cluster"), "count": sum(1 for x in clusterizadas if x.get("cluster") == c.get("cluster"))}
        for c in clusterizadas[:10]
    ]

    logger.info(f"[Analista] {len(scores)} ofertas analisadas")
    return state
