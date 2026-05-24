"""Testes para o gestor (StateGraph)."""
import asyncio
import pytest


class TestBuildGestor:
    def test_gestor_compila(self):
        from src.agents.gestor import build_gestor
        g = build_gestor()
        nodes = list(g.get_graph().nodes)
        assert "__start__" in nodes
        assert "__end__" in nodes
        assert "coletar" in nodes
        assert "analisar" in nodes
        assert "sintetizar" in nodes

    def test_gestor_tem_11_nos(self):
        from src.agents.gestor import build_gestor
        g = build_gestor()
        assert len(list(g.get_graph().nodes)) == 11

    def test_gestor_edges(self):
        from src.agents.gestor import build_gestor
        g = build_gestor()
        edges = list(g.get_graph().edges)
        edge_pairs = [(str(e[0]), str(e[1])) for e in edges]
        assert ("coletar", "extrair") in edge_pairs
        assert ("analisar", "persistir_scores") in edge_pairs
        assert ("sintetizar", "__end__") in edge_pairs


@pytest.mark.slow
class TestRunPipeline:
    @pytest.mark.asyncio
    async def test_run_pipeline_demo_fii(self):
        from src.agents.gestor import run_pipeline

        result = await run_pipeline(baixar_pdfs=False, force=True, demo=True)

        assert isinstance(result, dict)
        assert result["macro"]["regime_mercado"] == "demo_fechamento_spreads"
        assert len(result.get("ofertas", [])) >= 5
        assert result.get("analise", {}).get("scores")
        assert all(o.get("produto") == "fii" for o in result.get("ofertas", []))

    @pytest.mark.asyncio
    async def test_run_pipeline_real_retorna_dict(self):
        from src.agents.gestor import run_pipeline

        result = await asyncio.wait_for(run_pipeline(baixar_pdfs=False), timeout=330)

        assert isinstance(result, dict)
        assert "analise" in result
        assert "ofertas" in result
        assert len(result.get("ofertas", [])) > 0
        assert result.get("macro")
        assert result.get("graphrag_indexado") is True
