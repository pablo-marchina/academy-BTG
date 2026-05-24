from __future__ import annotations
import logging
from typing import Optional

from langchain_core.tools import tool

from ..vectorstore.graphrag import get_graphrag
from ..vectorstore.qdrant_store import buscar_ofertas_similares, buscar_por_produto

logger = logging.getLogger(__name__)


@tool
def graph_query(pergunta: str) -> str:
    """Consulta o grafo de conhecimento do mercado de ofertas primárias.
    Use para perguntas sobre emissores, coordenadores, ratings e relacionamentos entre eles.
    Ex: 'quais ofertas o BTG coordenou?', 'quem são os coordenadores da Petrobras?'"""
    try:
        g = get_graphrag()
        res = g.graph_query(pergunta)
        return f"[Fonte: GraphRAG] {res}"
    except Exception as e:
        logger.error(f"GraphRAG failed: {e}")
        from ..db.engine import SessionLocal
        from ..db.models import Oferta
        session = SessionLocal()
        try:
            total = session.query(Oferta).count()
            return f"[Fallback SQL] Total de ofertas registradas: {total}. Busque por similaridade semântica para detalhes."
        finally:
            session.close()


@tool
def semantic_search(query: str, produto: str = "", score_min: float = 0.0, limite: int = 10) -> str:
    """Busca ofertas por similaridade semântica no vetor store.
    Use para encontrar ofertas parecidas com um conceito ou descrição.
    Parâmetros: query (descrição), produto (filtro), score_min, limite."""
    filtros = {}
    if produto:
        filtros["produto"] = produto
    try:
        resultados = buscar_ofertas_similares(
            query, filtros=filtros if filtros else None,
            limite=limite, score_min=score_min,
        )
    except Exception as e:
        logger.error(f"Qdrant failed: {e}")
        # Fallback SQL
        from ..db.engine import SessionLocal
        from ..db.models import Oferta
        session = SessionLocal()
        try:
            q = session.query(Oferta)
            if produto:
                q = q.filter(Oferta.produto == produto)
            fallback_res = q.limit(limite).all()
            if not fallback_res:
                return "[Fallback SQL] Nenhuma oferta encontrada."
            linhas = [f"[Fonte: SQLite DB Fallback] Encontradas {len(fallback_res)} ofertas:"]
            for o in fallback_res:
                q_dados = getattr(o, 'qualidade_dados', 'N/A')
                est = "[Estimada]" if getattr(o, 'is_taxa_estimada', False) else ""
                linhas.append(f"- {o.emissor} | {o.produto} | {o.taxa_raw} {est} | Fonte: {o.fonte} | Coleta: {o.data_coleta} | Qualidade: {q_dados}")
            return "\n".join(linhas)
        finally:
            session.close()

    if not resultados:
        return "Nenhuma oferta encontrada."
    linhas = [f"[Fonte: Qdrant VectorStore] Encontradas {len(resultados)} ofertas similares:"]
    for r in resultados:
        # Pega flags e metadata se existirem no payload de Qdrant
        meta = r.get("metadata", {})
        est = "[Estimada]" if meta.get("is_taxa_estimada") else ""
        fonte = meta.get("fonte", r.get("fonte", "Desconhecida"))
        coleta = meta.get("data_coleta", "N/A")
        q_dados = meta.get("qualidade_dados", "N/A")
        linhas.append(
            f"- {r.get('emissor', '?')} | {r.get('produto', '?')} | "
            f"{r.get('taxa_raw', '?')} {est} | score={r.get('score', 0)} "
            f"(sim: {r.get('similaridade', 0):.3f}) | Fonte: {fonte} | Coleta: {coleta} | Qualidade: {q_dados}"
        )
    return "\n".join(linhas)


@tool
def similar_offerings(codigo: str) -> str:
    """Encontra ofertas similares a uma oferta específica pelo código ISIN ou ID.
    Ex: 'BRENEVDBSOR8' ou 'ENEVA'"""
    g = get_graphrag()
    todas = g.resumo_mercado()
    return (
        f"Mercado possui {todas['total_ofertas']} ofertas, "
        f"{todas['total_emissores']} emissores e "
        f"{todas['total_coordenadores']} coordenadores.\n"
        f"Top coordenadores: " +
        ", ".join(f"{n} ({c} ofertas)" for n, c in todas.get("top_coordenadores", [])[:5])
    )


@tool
def market_overview() -> str:
    """Retorna um resumo geral do mercado de ofertas primárias:
    total de ofertas, emissores, coordenadores, top coordenadores e emissores."""
    g = get_graphrag()
    r = g.resumo_mercado()
    return (
        f"📊 RESUMO DO MERCADO\n"
        f"Total de ofertas: {r['total_ofertas']}\n"
        f"Total de emissores: {r['total_emissores']}\n"
        f"Total de coordenadores: {r['total_coordenadores']}\n\n"
        f"Top coordenadores:\n" +
        "\n".join(f"  {i+1}. {n} ({c} ofertas)" for i, (n, c) in enumerate(r.get("top_coordenadores", [])[:5])) +
        f"\n\nTop emissores:\n" +
        "\n".join(f"  {i+1}. {n} ({c} ofertas)" for i, (n, c) in enumerate(r.get("top_emissores", [])[:5]))
    )
