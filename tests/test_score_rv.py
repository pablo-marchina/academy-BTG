from __future__ import annotations

import pytest

from src.analytics.score_rv import calcular_score_rv


def test_calcular_score_rv_base():
    oferta = {
        "codigo": "RV001",
        "emissor": "Empresa Exemplo",
        "tipo_oferta": "IPO",
        "volume_mm": 800,
        "coordenador": "BTG Pactual",
        "preco_min": 15.0,
        "preco_max": 18.0,
        "lockup_dias": 180,
    }
    result = calcular_score_rv(oferta)
    assert result["tipo_score"] == "rv"
    assert result["score_total"] > 0
    assert not result["is_follow_on"]


def test_calcular_score_rv_follow_on():
    oferta = {
        "codigo": "RV002",
        "emissor": "Empresa Listada",
        "tipo_oferta": "FOLLOW_ON",
        "volume_mm": 500,
        "coordenador": "XP",
        "preco_min": 20.0,
        "preco_max": 22.0,
        "lockup_dias": 90,
        "preco_oferta": 21.0,
        "preco_tela": 22.5,
        "quantidade_ofertada": 10_000_000,
        "quantidade_existente": 80_000_000,
    }
    result = calcular_score_rv(oferta)
    assert result["is_follow_on"]
    assert "desconto_tela" in result["decomposicao"]


def test_calcular_score_rv_minimo():
    oferta = {"codigo": "RV003", "emissor": "Minimo"}
    result = calcular_score_rv(oferta)
    assert result["score_total"] >= 0
