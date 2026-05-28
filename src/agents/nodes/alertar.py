from __future__ import annotations

import logging

from ...notifiers.multi_channel import alertar_todos_canais
from ...notifiers.profile_alerts import processar_alertas_por_perfil
from ..state import PipelineState

logger = logging.getLogger(__name__)

SCORE_ALERTA_THRESHOLD = 65.0


def node_alertar(state: PipelineState) -> PipelineState:
    scores = state.get("analise", {}).get("scores", [])
    ofertas = state.get("ofertas", [])
    macro = state.get("macro", {})

    if scores and ofertas:
        enviadas = alertar_todos_canais(
            ofertas,
            scores,
            macro,
            canais=["telegram", "slack", "whatsapp"],
            limite=5,
            threshold=SCORE_ALERTA_THRESHOLD,
        )
        state["analise"]["alertas_enviados"] = enviadas
        logger.info("[Alertas] Alertas enviados: %s", enviadas)

        try:
            processar_alertas_por_perfil(ofertas, scores, macro)
        except Exception as e:
            logger.warning("[Alertas] Erro em alertas por perfil: %s", e)

    return state
