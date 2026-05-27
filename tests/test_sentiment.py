from __future__ import annotations

from unittest.mock import patch

import pytest

from src.analytics.sentiment import (
    CACHE,
    analisar_sentimento,
    classificar_noticia,
)


def test_classificar_noticia_positiva():
    with patch("src.analytics.sentiment._classificar_via_groq", return_value=1.0):
        score = classificar_noticia("Empresa anuncia lucro recorde de R$ 1 bilhao")
        assert score > 0


def test_classificar_noticia_negativa():
    with patch("src.analytics.sentiment._classificar_via_groq", return_value=-1.0):
        score = classificar_noticia("Empresa entra com pedido de recuperacao judicial")
        assert score < 0


def test_analisar_sentimento_sem_emissor():
    assert analisar_sentimento("") is None


def test_analisar_sentimento_cache():
    emissor = "EMPRESA CACHE"
    fake_result = {
        "emissor": emissor,
        "score_agregado": 0.5,
        "classificacao": "positivo",
        "confianca": "alta",
        "qtd_noticias": 10,
        "qtd_fatos_relevantes": 2,
        "periodo_dias": 30,
        "data_analise": "2026-01-01T00:00:00",
    }
    CACHE[emissor.upper().strip()] = (fake_result, __import__("datetime").datetime.now())
    result = analisar_sentimento(emissor)
    assert result == fake_result
    CACHE.clear()
