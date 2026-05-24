from __future__ import annotations

import logging

from ...collectors.pipeline import CollectionPipeline
from ...utils.serialization import to_json_safe
from ..state import PipelineState

logger = logging.getLogger(__name__)


async def node_coletar(state: PipelineState) -> PipelineState:
    pipeline = CollectionPipeline()
    ofertas, documentos, macro = await pipeline.run(
        data_inicio=state["data_inicio"],
        data_fim=state.get("data_fim"),
        baixar_pdfs=state.get("baixar_pdfs", True),
        demo=state.get("demo", False),
    )
    curvas = {} if state.get("demo", False) else await pipeline.fetch_curvas()

    state["ofertas"] = [to_json_safe(o) for o in ofertas]
    state["documentos"] = [to_json_safe(d) for d in documentos]
    state["macro"] = to_json_safe(macro)
    state["curvas"] = to_json_safe(curvas)
    return state
