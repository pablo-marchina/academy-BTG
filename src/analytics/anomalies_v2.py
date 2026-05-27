from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional

from ..db.engine import SessionLocal
from ..db.models import Oferta

logger = logging.getLogger(__name__)


def _get_distribuicao(
    tipo: str,
    indexador: Optional[str] = None,
    rating: Optional[str] = None,
) -> List[float]:
    session = SessionLocal()
    try:
        q = session.query(Oferta).filter(
            Oferta.produto.isnot(None),
        )
        if tipo:
            q = q.filter(Oferta.produto.ilike(f"%{tipo}%"))
        if indexador:
            q = q.filter(Oferta.indexador == indexador)
        if rating:
            r = rating.upper().strip()
            q = q.filter(Oferta.rating.ilike(f"{r[:2]}%"))

        valores = []
        for o in q.all():
            spread = o.spread_curva_bps
            if spread is not None:
                valores.append(spread)
        return valores
    finally:
        session.close()


def _z_score(valor: float, media: float, std: float) -> float:
    if std == 0:
        return 0
    return (valor - media) / std


def _calcular_estatisticas(valores: List[float]) -> tuple:
    if not valores:
        return 0, 0, 0, 0
    n = len(valores)
    media = sum(valores) / n
    var = sum((v - media) ** 2 for v in valores) / n if n > 0 else 0
    std = var ** 0.5
    sorted_vals = sorted(valores)
    p10 = sorted_vals[int(n * 0.1)] if n > 1 else sorted_vals[0]
    p90 = sorted_vals[min(int(n * 0.9), n - 1)] if n > 1 else sorted_vals[-1]
    return media, std, p10, p90


def detectar_anomalias_v2(oferta: Dict[str, Any]) -> List[Dict[str, Any]]:
    anomalias: List[Dict[str, Any]] = []
    produto = oferta.get("produto", "")
    indexador = oferta.get("indexador")
    rating = oferta.get("rating")
    spread = oferta.get("spread_bps") or oferta.get("spread_curva_bps")
    prazo_meses = oferta.get("prazo_meses")
    score = oferta.get("score_total") or oferta.get("score_atratividade")

    distribuicao = _get_distribuicao(produto, indexador, rating)
    media, std, p10, p90 = _calcular_estatisticas(distribuicao)

    if spread is not None and std > 0:
        z = _z_score(spread, media, std)
        if abs(z) >= 2:
            anomalias.append({
                "tipo": "residual_xai",
                "severidade": "alto" if abs(z) >= 3 else "medio",
                "valor": round(spread, 2),
                "media_referencia": round(media, 2),
                "z_score": round(z, 2),
                "descricao": f"Spread {spread:.0f} bps destoa da média {media:.0f} bps (z={z:.2f}) para {produto}/{rating}",
                "confianca": "alta" if len(distribuicao) >= 20 else "media" if len(distribuicao) >= 5 else "baixa",
                "acionavel": True,
                "n_amostra": len(distribuicao),
            })

    if spread is not None and distribuicao and len(distribuicao) > 10:
        percentile_rank = sum(1 for v in distribuicao if v < spread) / len(distribuicao)
        if percentile_rank >= 0.90 or percentile_rank <= 0.10:
            extremo = "acima" if percentile_rank >= 0.90 else "abaixo"
            anomalias.append({
                "tipo": "percentil_taxa",
                "severidade": "medio",
                "valor": round(spread, 2),
                "percentil": round(percentile_rank, 2),
                "descricao": f"Spread no percentil {percentile_rank:.0%} — {extremo} do esperado para {produto}",
                "confianca": "alta" if len(distribuicao) >= 30 else "media",
                "acionavel": True,
                "n_amostra": len(distribuicao),
            })

    if prazo_meses is not None:
        prazos_dist = _get_distribuicao(produto)
        if len(prazos_dist) > 5:
            media_prazo = sum(prazos_dist) / len(prazos_dist)
            std_prazo = (sum((v - media_prazo) ** 2 for v in prazos_dist) / len(prazos_dist)) ** 0.5
            if std_prazo > 0:
                z_prazo = _z_score(prazo_meses, media_prazo, std_prazo)
                if abs(z_prazo) >= 2.5:
                    anomalias.append({
                        "tipo": "prazo_atipico",
                        "severidade": "alto",
                        "valor": prazo_meses,
                        "media_referencia": round(media_prazo, 1),
                        "z_score": round(z_prazo, 2),
                        "descricao": f"Prazo de {prazo_meses:.0f} meses atípico (z={z_prazo:.2f}) para {produto}",
                        "confianca": "media" if len(prazos_dist) >= 10 else "baixa",
                        "acionavel": True,
                        "n_amostra": len(prazos_dist),
                    })

    for a in anomalias:
        if a.get("confianca") == "baixa":
            a["acionavel"] = False
            a["descricao"] += " (indicativa, não acionável)"
            if a.get("severidade") == "alto":
                a["severidade"] = "medio"

    return anomalias
