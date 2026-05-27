from __future__ import annotations

import pytest

from src.analytics.math_engine import (
    calcular_percentile,
    calcular_premio_credito,
    calcular_spread_vs_benchmark,
    calcular_urgency_score,
    du_to_dc,
    interpolar_vertice_di,
    normalizar_por_percentil,
    to_tea,
)


def test_to_tea_cdi():
    result = to_tea("CDI", 2.5, 14.25, 4.5)
    assert result == 14.25 * 0.025


def test_to_tea_ipca():
    result = to_tea("IPCA+", 6.0, 14.25, 4.5)
    expected = ((1 + 4.5 / 100) * (1 + 6.0 / 100) - 1) * 100
    assert abs(result - expected) < 0.01


def test_to_tea_pre():
    result = to_tea("PRE", 15.0, 14.25, 4.5)
    assert result == 15.0


def test_to_tea_none():
    assert to_tea("", 10.0, 14.25, 4.5) is None


def test_du_to_dc():
    assert du_to_dc(252) == 352
    assert du_to_dc(0) == 0


def test_interpolar_vertice_di():
    curva = [{"prazo_dias": 30, "taxa": 13.5}, {"prazo_dias": 60, "taxa": 14.0}]
    result = interpolar_vertice_di(45, curva)
    assert result is not None
    assert 13.5 < result < 14.0


def test_interpolar_vertice_di_vazio():
    assert interpolar_vertice_di(30, []) is None


def test_calcular_urgency_score():
    assert calcular_urgency_score(0, 70) == 100.0
    assert calcular_urgency_score(5, 70) == 70.0
    assert calcular_urgency_score(30, 70) == 30.0
    assert calcular_urgency_score(60, 70) == 10.0
    assert calcular_urgency_score(None, 70) == 50.0


def test_calcular_premio_credito():
    assert calcular_premio_credito("AAA") == 100
    assert calcular_premio_credito("D") == 30.0
    assert calcular_premio_credito("") == 50.0
    assert calcular_premio_credito(None) == 50.0


def test_calcular_spread_vs_benchmark():
    result = calcular_spread_vs_benchmark(12.5, "CDI", 14.25, 4.5, 15.0)
    assert result is not None


def test_calcular_percentile():
    result = calcular_percentile(30, [10, 20, 30, 40, 50])
    assert result == 0.4


def test_normalizar_por_percentil():
    result = normalizar_por_percentil(30, [10, 20, 30, 40, 50])
    assert 0 < result < 100
