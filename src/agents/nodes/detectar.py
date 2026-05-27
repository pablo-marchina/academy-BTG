from __future__ import annotations

import asyncio
import logging

from ..state import PipelineState

logger = logging.getLogger(__name__)


async def node_detectar_pre_publica(state: PipelineState) -> PipelineState:
    detectacoes = []
    try:
        from ...collectors.ri_empresas import RICollector
        from ...collectors.securitizadoras import SecuritizadoraCollector

        sec = SecuritizadoraCollector()
        ri = RICollector()

        resultados = await asyncio.gather(
            sec.collect(),
            ri.collect(),
            return_exceptions=True,
        )

        for resultado in resultados:
            if isinstance(resultado, Exception):
                logger.warning("[Detectar] Erro: %s", resultado)
            elif isinstance(resultado, list):
                detectacoes.extend(resultado)

        logger.info("[Detectar] %s deteccoes pre-publica", len(detectacoes))
    except Exception as e:
        logger.warning("[Detectar] Erro geral: %s", e)

    state["detectacoes_pre_publica"] = detectacoes
    return state
