from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional

from .anomalies_v2 import detectar_anomalias_v2
from .math_engine import calcular_urgency_score

logger = logging.getLogger(__name__)


def avaliar_oportunidade(
    oferta: Dict[str, Any],
    score: Optional[Dict[str, Any]] = None,
    contexto_macro: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    score_data = score or oferta.get("_score_result", {})
    score_total = score_data.get("score_total") if score_data else oferta.get("score_atratividade")
    if score_total is None:
        score_total = 50

    anomalias = detectar_anomalias_v2(oferta)
    n_anomalias_alta = sum(1 for a in anomalias if a.get("severidade") == "alto")
    n_anomalias_media = sum(1 for a in anomalias if a.get("severidade") == "medio")
    n_anomalias_acionaveis = sum(1 for a in anomalias if a.get("acionavel", True))

    prazo_reserva = oferta.get("prazo_reserva_dias")
    urgency = calcular_urgency_score(prazo_reserva, score_total)

    razoes = []

    if score_total >= 70 and n_anomalias_acionaveis == 0:
        veredito: Literal["QUENTE", "MORNA", "FRIA"] = "QUENTE"
        razoes.append(f"Score alto ({score_total:.0f}) sem anomalias relevantes")
        if urgency >= 70:
            razoes.append("Urgência alta — oferta próxima do fechamento")
    elif score_total >= 50 and n_anomalias_alta == 0:
        veredito = "MORNA"
        razoes.append(f"Score moderado ({score_total:.0f})")
        if n_anomalias_media > 0:
            razoes.append(f"{n_anomalias_media} anomalia(s) de média severidade")
        if urgency >= 70:
            razoes.append("Urgência alta — oferta próxima do fechamento")
    else:
        veredito = "FRIA"
        if score_total < 50:
            razoes.append(f"Score baixo ({score_total:.0f})")
        if n_anomalias_alta > 0:
            razoes.append(f"{n_anomalias_alta} anomalia(s) de alta severidade")
        if n_anomalias_acionaveis > 0:
            razoes.append("Anomalias acionáveis detectadas")

    return {
        "veredito": veredito,
        "score": score_total,
        "urgencia": urgency,
        "n_anomalias": len(anomalias),
        "n_anomalias_acionaveis": n_anomalias_acionaveis,
        "razoes": razoes,
        "anomalias": anomalias,
    }
