from __future__ import annotations


def test_ticker_observado_em_codigo_de_negociacao():
    from src.extractors.structured import _ticker_observado

    texto = "As cotas terao Codigo de negociacao na B3: VRTM11."

    assert _ticker_observado(texto) == "VRTM11"


def test_ticker_nao_observado_sem_contexto_explicito():
    from src.extractors.structured import _ticker_observado

    texto = "O fundo VRTM11 aparece em uma tabela comparativa de mercado."

    assert _ticker_observado(texto) is None


def test_ticker_observado_ambiguo_rejeitado():
    from src.extractors.structured import _ticker_observado

    texto = "Codigo de negociacao na B3: VRTM11. Ticker ABCD11."

    assert _ticker_observado(texto) is None
