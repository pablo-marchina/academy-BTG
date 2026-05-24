from __future__ import annotations

import logging

from ...config import settings
from ...notifiers.telegram import alertar_melhores_ofertas
from ..state import PipelineState

logger = logging.getLogger(__name__)

SCORE_ALERTA_THRESHOLD = 65.0


def node_alertar(state: PipelineState) -> PipelineState:
    if state.get("demo", False):
        state.setdefault("analise", {})["alertas_enviados"] = 0
        logger.info("[Alertas] Modo demo — envio externo pulado")
        return state

    scores = state.get("analise", {}).get("scores", [])
    ofertas = state.get("ofertas", [])
    macro = state.get("macro", {})

    if scores and ofertas:
        enviadas = alertar_melhores_ofertas(
            ofertas, scores, macro,
            limite=5, threshold=SCORE_ALERTA_THRESHOLD,
        )
        state["analise"]["alertas_enviados"] = enviadas
        if enviadas:
            logger.info(f"[Alertas] {enviadas} alertas enviados via Telegram")

    return state
