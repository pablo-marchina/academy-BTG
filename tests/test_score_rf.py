from __future__ import annotations

import pytest

from src.analytics.score_rf import (
    PESOS_RF,
    calcular_score_rf,
)


def test_calcular_score_rf_minimo():
    oferta = {
        "codigo": "TEST001",
        "emissor": "Teste",
        "produto": "debenture",
        "indexador": "CDI",
        "taxa_raw": "CDI + 2.5%",
        "rating": "AAA",
        "coordenador": "BTG Pactual",
        "vencimento": "2030-12-31",
    }
    result = calcular_score_rf(oferta)
    assert result["score_total"] > 0
    assert result["tipo_score"] == "rf"
    assert "decomposicao" in result
    assert "tea" in result["decomposicao"]


def test_calcular_score_rf_sem_taxa():
    oferta = {
        "codigo": "TEST002",
        "emissor": "Teste",
        "produto": "debenture",
    }
    result = calcular_score_rf(oferta)
    assert result["score_total"] <= 40
    assert result["qualidade_dados"] == "baixa"


def test_calcular_score_rf_com_macro():
    oferta = {
        "codigo": "TEST003",
        "emissor": "Teste",
        "produto": "cri",
        "indexador": "IPCA+",
        "taxa_raw": "IPCA + 6.5%",
        "rating": "AA+",
        "coordenador": "XP",
        "vencimento": "2035-06-15",
    }
    macro = {"selic_atual": 14.25, "ipca_12m": 4.5, "regime_mercado": "aperto"}
    result = calcular_score_rf(oferta, contexto_macro=macro)
    assert result["score_total"] > 0


def test_calcular_score_rf_isenta():
    oferta = {
        "codigo": "TEST004",
        "emissor": "Teste",
        "produto": "debenture incentivada",
        "indexador": "IPCA+",
        "taxa_raw": "IPCA + 5.0%",
        "rating": "AAA",
        "coordenador": "BTG Pactual",
        "vencimento": "2032-01-01",
    }
    result = calcular_score_rf(oferta)
    assert result["decomposicao"]["incentivo_fiscal"]["contribuicao"] > 0
