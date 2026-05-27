from __future__ import annotations

import asyncio
import inspect
import logging
import time
from collections import Counter
from datetime import date, timedelta
from typing import Any, Dict, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from ..config import settings
from ..utils.serialization import to_json_safe
from .nodes import (
    node_alertar,
    node_analisar,
    node_coletar,
    node_detectar_pre_publica,
    node_extrair_documentos,
    node_graphrag_index,
    node_persistir,
    node_persistir_scores,
    node_sintetizar,
)
from .state import PipelineState

logger = logging.getLogger(__name__)


def _registrar_erro(name: str):
    try:
        from ..api.metrics import registrar_erro as _re
        _re(name)
    except Exception:
        pass


def _wrap_node(name: str, func):
    async def wrapped(state: PipelineState) -> PipelineState:
        try:
            if inspect.iscoroutinefunction(func):
                result = await func(state)
            else:
                result = func(state)
            return result
        except Exception as e:
            _registrar_erro(name)
            state.setdefault("erros", []).append(f"{name}: {e}")
            logger.error(f"[{name}] Erro: {e}")
            return state
    return wrapped


def _resultado_cacheado(data_inicio: date, data_fim: date) -> Dict[str, Any]:
    from ..db.engine import SessionLocal
    from ..db.models import MacroDiaria, Oferta

    session = SessionLocal()
    try:
        ofertas = [
            {
                "codigo": o.codigo,
                "id": o.id,
                "fonte": o.fonte,
                "produto": o.produto,
                "emissor": o.emissor,
                "indexador": o.indexador,
                "taxa_raw": o.taxa_raw,
                "vencimento": o.vencimento,
                "rating": o.rating,
                "coordenador": o.coordenador,
                "volume_mm": o.volume_mm,
                "score_atratividade": o.score_atratividade,
            }
            for o in session.query(Oferta).order_by(Oferta.atualizado_em.desc()).limit(200).all()
        ]
        macro_row = session.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
        macro = {}
        if macro_row:
            macro = {
                "selic_atual": macro_row.selic_atual,
                "selic_proxima": macro_row.selic_proxima,
                "ipca_12m": macro_row.ipca_12m,
                "ipca_proximo_12m": macro_row.ipca_proximo_12m,
                "igpm_12m": macro_row.igpm_12m,
                "ptax_dolar": macro_row.ptax_dolar,
                "regime_mercado": macro_row.regime_mercado,
                "curva_di": macro_row.curva_di,
            }
        return {
            "status": "skipped",
            "mensagem": f"Pipeline ja executado para {data_inicio} a {data_fim}",
            "data_inicio": data_inicio,
            "data_fim": data_fim,
            "ofertas": ofertas,
            "documentos": [],
            "extracoes": [],
            "ofertas_normalizadas": ofertas,
            "macro": macro,
            "curvas": {},
            "analise": {"resumo": "Execucao reaproveitada do historico"},
            "detectacoes_pre_publica": [],
            "graphrag_indexado": bool(ofertas),
            "erros": [],
            "resumo_fontes": _resumo_fontes(ofertas),
        }
    finally:
        session.close()


def _resumo_fontes(ofertas: list[dict]) -> dict:
    fontes_ofertas = Counter(str(o.get("fonte") or "desconhecida") for o in ofertas)
    fontes_campos = Counter()
    ofertas_com_fontes_campo = 0
    for oferta in ofertas:
        metadata = oferta.get("metadata") or oferta.get("metadata_json") or {}
        if not isinstance(metadata, dict):
            continue
        fontes = metadata.get("fontes_indicadores_fii") or {}
        if fontes:
            ofertas_com_fontes_campo += 1
        for fonte in fontes.values():
            fontes_campos[str(fonte or "desconhecida")] += 1
    return {
        "ofertas_por_fonte": dict(sorted(fontes_ofertas.items())),
        "campos_por_fonte": dict(sorted(fontes_campos.items())),
        "ofertas_com_fontes_campo": ofertas_com_fontes_campo,
    }


def build_gestor() -> StateGraph:
    workflow = StateGraph(PipelineState)

    workflow.add_node("coletar", _wrap_node("coletar", node_coletar))
    workflow.add_node("extrair", _wrap_node("extrair", node_extrair_documentos))
    workflow.add_node("persistir", _wrap_node("persistir", node_persistir))
    workflow.add_node("analisar", _wrap_node("analisar", node_analisar))
    workflow.add_node("persistir_scores", _wrap_node("persistir_scores", node_persistir_scores))
    workflow.add_node("graphrag", _wrap_node("graphrag", node_graphrag_index))
    workflow.add_node("detectar", _wrap_node("detectar", node_detectar_pre_publica))
    workflow.add_node("alertar", _wrap_node("alertar", node_alertar))
    workflow.add_node("sintetizar", _wrap_node("sintetizar", node_sintetizar))

    workflow.set_entry_point("coletar")
    workflow.add_edge("coletar", "extrair")
    workflow.add_edge("extrair", "persistir")
    workflow.add_edge("persistir", "analisar")
    workflow.add_edge("analisar", "persistir_scores")
    workflow.add_edge("persistir_scores", "graphrag")
    workflow.add_edge("graphrag", "detectar")
    workflow.add_edge("detectar", "alertar")
    workflow.add_edge("alertar", "sintetizar")
    workflow.add_edge("sintetizar", END)

    checkpointer = MemorySaver()
    return workflow.compile(checkpointer=checkpointer)


async def run_pipeline(
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
    baixar_pdfs: bool = True,
    force: bool = False,
) -> Dict[str, Any]:
    if not data_inicio:
        data_inicio = date.today() - timedelta(days=settings.DATE_LOOKBACK_DAYS)
    if not data_fim:
        data_fim = date.today()

    if not force:
        try:
            from sqlalchemy import func

            from ..db.engine import SessionLocal, init_db
            from ..db.models import PipelineRun
            init_db()
            session = SessionLocal()
            ultimo = session.query(func.max(PipelineRun.criado_em)).filter(
                PipelineRun.data_inicio == data_inicio,
                PipelineRun.data_fim == data_fim,
                PipelineRun.status == "concluido",
            ).scalar()
            session.close()
            if ultimo:
                logger.info(f"[Pipeline] Pulando: pipeline ja executado em {ultimo.date()}")
                return to_json_safe(_resultado_cacheado(data_inicio, data_fim))
        except Exception as e:
            logger.warning(f"[Pipeline] Erro ao verificar idempotencia: {e}")

    gestor = build_gestor()

    state: PipelineState = {
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "baixar_pdfs": baixar_pdfs,
        "erros": [],
        "ofertas": [],
        "documentos": [],
        "extracoes": [],
        "ofertas_normalizadas": [],
        "macro": {},
        "curvas": {},
        "relatorio_expansao": {},
        "analise": {},
        "detectacoes_pre_publica": [],
        "graphrag_indexado": False,
        "mensagem_usuario": "",
        "mensagem_resposta": "",
    }

    inicio = time.time()
    config = {"configurable": {"thread_id": f"pipeline_{data_inicio}_{int(inicio)}"}}
    result = await gestor.ainvoke(state, config)
    result = to_json_safe(result)
    duracao = time.time() - inicio

    ofertas = result.get("ofertas", [])
    documentos = result.get("documentos", [])
    erros = result.get("erros", [])
    resumo_fontes = _resumo_fontes(ofertas)
    result["resumo_fontes"] = resumo_fontes

    try:
        from ..api.metrics import registrar_coleta, registrar_duracao, registrar_ultima_coleta
        for o in ofertas:
            registrar_coleta(o.get("fonte", "desconhecida"))
        registrar_duracao(duracao)
        registrar_ultima_coleta()
    except Exception:
        pass

    try:
        from ..db.engine import SessionLocal, init_db
        from ..db.models import PipelineRun
        init_db()
        session = SessionLocal()
        session.add(PipelineRun(
            data_inicio=data_inicio,
            data_fim=data_fim,
            duracao_segundos=round(duracao, 1),
            n_ofertas=len(ofertas),
            n_documentos=len(documentos),
            n_erros=len(erros),
            erros="; ".join(erros[:10]) if erros else None,
            baixou_pdfs=baixar_pdfs,
            status="concluido" if not erros else "com_erros",
        ))
        session.commit()
        session.close()
    except Exception:
        pass

    try:
        from ..notifiers.webhook import notificar_oferta_webhook
        scores = result.get("analise", {}).get("scores", [])
        for i, o in enumerate(ofertas[:3]):
            s = scores[i] if i < len(scores) else None
            import asyncio
            asyncio.ensure_future(notificar_oferta_webhook(o, s))
    except Exception:
        pass

    logger.info(
        "[Pipeline] Concluido em %.0fs, %s ofertas, %s erros, fontes=%s",
        duracao,
        len(ofertas),
        len(erros),
        resumo_fontes.get("ofertas_por_fonte", {}),
    )

    return result


if __name__ == "__main__":
    async def main():
        result = await run_pipeline()
        print(result.get("analise", {}).get("resumo", ""))

    asyncio.run(main())
