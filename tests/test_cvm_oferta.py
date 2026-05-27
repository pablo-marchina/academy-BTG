"""Testes para o coletor CVM Oferta (filtro de produtos)."""
from datetime import date
from unittest.mock import AsyncMock, patch

import pytest


class TestProdutosRF:
    def test_produtos_rf_exatos(self):
        from src.collectors.cvm_oferta import PRODUTOS_RF
        assert "debêntures" in PRODUTOS_RF
        assert "debênture" in PRODUTOS_RF
        assert "cotas de fii" in PRODUTOS_RF
        assert "cotas de fip" in PRODUTOS_RF
        assert "cotas de fiagro - fii" in PRODUTOS_RF
        assert "fii" in PRODUTOS_RF
        assert "fip" in PRODUTOS_RF
        assert "cri" in PRODUTOS_RF
        assert "cra" in PRODUTOS_RF
        assert "cdb" in PRODUTOS_RF

    def test_substring_nao_casa_falso_positivo(self):
        from src.collectors.cvm_oferta import PRODUTOS_RF
        assert "cotas" not in PRODUTOS_RF
        assert "fiagro" not in PRODUTOS_RF
        assert "debêntu" not in PRODUTOS_RF


@pytest.mark.asyncio
async def test_parse_resolucao160_filtro_exato():
    import pandas as pd

    from src.collectors.cvm_oferta import _parse_resolucao160
    data_inicio = date(2020, 1, 1)
    df = pd.DataFrame([
        {"Valor_Mobiliario": "debêntures", "Nome_Emissor": "Empresa A", "Data_Registro": "2024-01-01"},
        {"Valor_Mobiliario": "cotas de fii", "Nome_Emissor": "Fundo B", "Data_Registro": "2024-01-01"},
        {"Valor_Mobiliario": "cotas de fiagro - fii", "Nome_Emissor": "Fundo C", "Data_Registro": "2024-01-01"},
        {"Valor_Mobiliario": "debênture", "Nome_Emissor": "Empresa D", "Data_Registro": "2024-01-01"},
        {"Valor_Mobiliario": "cri", "Nome_Emissor": "Securitizadora E", "Data_Registro": "2024-01-01"},
    ])
    ofertas = _parse_resolucao160(df, data_inicio)
    assert len(ofertas) == 5


@pytest.mark.asyncio
async def test_parse_resolucao160_rejeita_desconhecido():
    import pandas as pd

    from src.collectors.cvm_oferta import _parse_resolucao160
    data_inicio = date(2020, 1, 1)
    df = pd.DataFrame([
        {"Valor_Mobiliario": "ações", "Nome_Emissor": "Empresa X", "Data_Registro": "2024-01-01"},
        {"Valor_Mobiliario": "opções de compra", "Nome_Emissor": "Empresa Y", "Data_Registro": "2024-01-01"},
    ])
    ofertas = _parse_resolucao160(df, data_inicio)
    assert len(ofertas) == 0


@pytest.mark.asyncio
async def test_parse_resolucao160_sem_produto():
    import pandas as pd

    from src.collectors.cvm_oferta import _parse_resolucao160
    data_inicio = date(2020, 1, 1)
    df = pd.DataFrame([
        {"Nome_Emissor": "Empresa Z", "Data_Registro": "2024-01-01"},
    ])
    ofertas = _parse_resolucao160(df, data_inicio)
    assert len(ofertas) == 0


@pytest.mark.asyncio
async def test_parse_ofertas_filtro_exato():
    import pandas as pd

    from src.collectors.cvm_oferta import _parse_ofertas
    data_inicio = date(2020, 1, 1)
    df = pd.DataFrame([
        {"Tipo_Ativo": "debêntures", "Nome_Emissor": "Empresa A", "Data_Emissao": "2024-01-01"},
        {"Tipo_Ativo": "cotas de fii", "Nome_Emissor": "Fundo B", "Data_Emissao": "2024-01-01"},
        {"Tipo_Ativo": "cri", "Nome_Emissor": "Sec E", "Data_Emissao": "2024-01-01"},
    ])
    ofertas = _parse_ofertas(df, data_inicio)
    assert len(ofertas) == 3


@pytest.mark.asyncio
async def test_parse_ofertas_rejeita_outros():
    import pandas as pd

    from src.collectors.cvm_oferta import _parse_ofertas
    data_inicio = date(2020, 1, 1)
    df = pd.DataFrame([
        {"Tipo_Ativo": "ações", "Nome_Emissor": "Empresa X", "Data_Emissao": "2024-01-01"},
    ])
    ofertas = _parse_ofertas(df, data_inicio)
    assert len(ofertas) == 0
