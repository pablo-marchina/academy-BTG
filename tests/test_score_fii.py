from __future__ import annotations

import pytest

from src.analytics.score_fii import calcular_score_fii_emissao


def test_calcular_score_fii_completo():
    oferta = {
        "codigo": "FII001",
        "emissor": "Fundo Teste",
        "volume_mm": 600,
        "gestor": "BTG Pactual",
        "taxa_adm": 0.8,
        "preco_oferta": 100.0,
        "p_vp": 0.95,
        "taxa_estruturacao": 2_000_000,
        "taxa_distribuicao": 1_000_000,
    }
    result = calcular_score_fii_emissao(oferta)
    assert result["tipo_score"] == "fii_emissao"
    assert result["score_total"] > 0
    assert "tamanho_emissao" in result["decomposicao"]


def test_calcular_score_fii_minimo():
    oferta = {"codigo": "FII002", "emissor": "Fundo Teste"}
    result = calcular_score_fii_emissao(oferta)
    assert result["score_total"] >= 0


def test_calcular_score_fii_gestora_top():
    oferta = {
        "codigo": "FII003",
        "emissor": "Fundo Teste",
        "volume_mm": 500,
        "gestor": "Kinea",
        "taxa_adm": 0.6,
        "preco_oferta": 100.0,
        "p_vp": 0.85,
    }
    result = calcular_score_fii_emissao(oferta, {"gestor": "Kinea"})
    assert result["score_total"] > 50
