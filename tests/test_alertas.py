from __future__ import annotations

import pytest
from src.analytics.alertas import (
    ALERTA_THRESHOLDS,
    _gerar_id,
    detectar_novas_ofertas_sem_btg,
    detectar_variacao_taxa,
    detectar_gap_btg_mercado,
    gerar_alertas,
)

def test_gerar_id_unique():
    ids = {_gerar_id() for _ in range(100)}
    assert len(ids) == 100

def test_gerar_id_length():
    assert len(_gerar_id()) == 8

def test_detectar_novas_ofertas_sem_btg_sem_ofertas():
    result = detectar_novas_ofertas_sem_btg()
    assert isinstance(result, list)

def test_detectar_variacao_taxa_sem_dados():
    result = detectar_variacao_taxa()
    assert isinstance(result, list)

def test_detectar_gap_btg_mercado_sem_dados():
    result = detectar_gap_btg_mercado()
    assert isinstance(result, list)

def test_gerar_alertas_vazio():
    result = gerar_alertas()
    assert isinstance(result, list)
