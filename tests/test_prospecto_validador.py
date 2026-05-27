from __future__ import annotations

import pytest

from src.extractors.prospecto_validador import validar_extracao


def test_validar_extracao_ok():
    extracao = {
        "taxa": 6.5,
        "indexador": "IPCA+",
        "prazo_meses": 60,
        "ticket_minimo": 1000,
    }
    result = validar_extracao(extracao, "rf")
    assert result["status"] == "OK"
    assert result["taxa_estimada"] is False
    assert len(result["falhas"]) == 0


def test_validar_extracao_taxa_fora_range():
    extracao = {
        "taxa": 50.0,
        "indexador": "CDI",
        "prazo_meses": 60,
    }
    result = validar_extracao(extracao, "rf")
    assert result["status"] == "QUARENTENA"
    assert result["taxa_estimada"] is True


def test_validar_extracao_multiplas_falhas():
    extracao = {
        "taxa": -5.0,
        "indexador": "INVALIDO",
        "prazo_meses": 500,
    }
    result = validar_extracao(extracao, "rf")
    assert result["status"] == "QUARENTENA"


def test_validar_extracao_indexador_invalido():
    extracao = {
        "taxa": 10.0,
        "indexador": "SELIC",
        "prazo_meses": 60,
    }
    result = validar_extracao(extracao, "rf")
    assert result["status"] == "DESCARTADA"


def test_validar_extracao_fii():
    extracao = {
        "volume": 5.0,
        "qtde_cotas": 60,
        "preco_emissao": 100.0,
    }
    result = validar_extracao(extracao, "fii")
    assert result["status"] == "OK"
