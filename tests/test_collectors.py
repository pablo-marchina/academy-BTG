"""Testes para coletores."""
import pytest
from unittest.mock import patch, AsyncMock


class TestBaseCollector:
    def test_rate_limiter(self):
        from src.collectors.base import RateLimiter
        rl = RateLimiter(max_requests=10, window_seconds=1.0)
        assert rl.max_requests == 10

    def test_get_http_client(self):
        from src.collectors.base import get_http_client
        client = get_http_client()
        assert client is not None


class TestSecuritizadoras:
    def test_detectar_produto(self):
        from src.collectors.securitizadoras import SecuritizadoraCollector
        c = SecuritizadoraCollector()
        assert c._detectar_produto("CRA emission") == "cra"
        assert c._detectar_produto("CRI test") == "cri"
        assert c._detectar_produto("FII fund") == "fii"
        assert c._detectar_produto("unknown") == "outro"

    def test_detectar_indexador(self):
        from src.collectors.securitizadoras import SecuritizadoraCollector
        c = SecuritizadoraCollector()
        assert c._detectar_indexador("CDI + 1.5%") == "cdi+"
        assert c._detectar_indexador("IPCA + 5%") == "ipca+"
        assert c._detectar_indexador("PRE 13%") == "pre"

    def test_extrair_taxa(self):
        from src.collectors.securitizadoras import SecuritizadoraCollector
        c = SecuritizadoraCollector()
        taxa1 = c._extrair_taxa("taxa de 1.35% a.a.")
        assert "1.35" in taxa1
        assert c._extrair_taxa("1,5x CDI") == "1,5x CDI"


class TestIndicadoresFII:
    def test_parse_indicadores_fii_html_normaliza_numeros_brasileiros(self):
        from src.collectors.fii_indicadores import parse_indicadores_fii_html

        html = """
        <table>
            <tr>
                <th>Papel</th><th>Segmento</th><th>Dividend Yield</th>
                <th>P/VP</th><th>Patrimonio</th><th>Liquidez diaria</th><th>Cotacao</th>
            </tr>
            <tr>
                <td>BTLG11</td><td>Logistica</td><td>9,84%</td>
                <td>0,94</td><td>R$ 4,20 bi</td><td>R$ 8,50 mi</td><td>R$ 101,20</td>
            </tr>
        </table>
        """

        indicadores = parse_indicadores_fii_html(html)

        assert indicadores["BTLG11"].segmento_fii == "Logistica"
        assert indicadores["BTLG11"].dividend_yield == pytest.approx(0.0984)
        assert indicadores["BTLG11"].p_vp == pytest.approx(0.94)
        assert indicadores["BTLG11"].patrimonio_mm == pytest.approx(4200)
        assert indicadores["BTLG11"].liquidez_diaria_mm == pytest.approx(8.5)
        assert indicadores["BTLG11"].preco_tela == pytest.approx(101.2)

    def test_enriquecer_ofertas_fii_preserva_dados_existentes(self):
        from src.collectors.fii_indicadores import IndicadorFII, enriquecer_ofertas_fii
        from src.models.raw import RawOffer

        oferta = RawOffer(
            id="oferta-1",
            fonte="teste",
            produto="fii",
            codigo="BTLG11",
            emissor="BTLG11",
            metadata={"ticker": "BTLG11", "p_vp": 0.91},
        )
        indicadores = {
            "BTLG11": IndicadorFII(
                ticker="BTLG11",
                segmento_fii="Logistica",
                patrimonio_mm=4200,
                dividend_yield=0.0984,
                p_vp=0.94,
                liquidez_diaria_mm=8.5,
            )
        }

        enriquecida = enriquecer_ofertas_fii([oferta], indicadores)[0]

        assert enriquecida.metadata["segmento_fii"] == "Logistica"
        assert enriquecida.metadata["dividend_yield"] == pytest.approx(0.0984)
        assert enriquecida.metadata["p_vp"] == pytest.approx(0.91)
        assert enriquecida.metadata["fonte_indicadores_fii"] == "local"

    def test_enriquecer_ofertas_fii_registra_fontes_por_campo(self):
        from src.collectors.fii_indicadores import IndicadorFII, enriquecer_ofertas_fii
        from src.models.raw import RawOffer

        oferta = RawOffer(
            id="oferta-1",
            fonte="teste",
            produto="fii",
            codigo="BTLG11",
            emissor="BTLG11",
            metadata={"ticker": "BTLG11"},
        )
        indicadores = {
            "BTLG11": IndicadorFII(
                ticker="BTLG11",
                dividend_yield=0.0984,
                p_vp=0.94,
                fonte="fundamentus:fii",
                fontes={
                    "dividend_yield": "fundamentus:fii",
                    "p_vp": "fundamentus:fii",
                },
            )
        }

        enriquecida = enriquecer_ofertas_fii([oferta], indicadores)[0]

        assert enriquecida.metadata["fonte_indicadores_fii"] == "fundamentus:fii"
        assert enriquecida.metadata["fontes_indicadores_fii"]["dividend_yield"] == "fundamentus:fii"
        assert enriquecida.metadata["fontes_indicadores_fii"]["p_vp"] == "fundamentus:fii"

    def test_parse_b3_fiis_listados(self):
        from src.collectors.fii_indicadores import parse_b3_fiis_listados

        html = "BTLG11 XPTO texto KNCR11 outro ativo PETR4"

        assert parse_b3_fiis_listados(html) == {"BTLG11", "KNCR11"}

    def test_parse_fundamentus_fii(self):
        from src.collectors.fii_indicadores import parse_fundamentus_fii

        html = """
        <h1>BTLG11</h1>
        Segmento ? Logistica
        Cotação ? R$ 101,20
        Patrimônio Líquido ? R$ 4.200.000.000
        Dividend Yield ? 9,84%
        P/VP ? 0,94
        """

        indicador = parse_fundamentus_fii(html, "BTLG11")

        assert indicador is not None
        assert indicador.segmento_fii == "Logistica"
        assert indicador.preco_tela == pytest.approx(101.2)
        assert indicador.liquidez_diaria_mm is None
        assert indicador.patrimonio_mm == pytest.approx(4200)
        assert indicador.dividend_yield == pytest.approx(0.0984)
        assert indicador.p_vp == pytest.approx(0.94)
        assert indicador.fontes["dividend_yield"] == "fundamentus:fii"
