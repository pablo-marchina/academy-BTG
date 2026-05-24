from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Tuple

from ..models.raw import RawDocument, RawOffer


def coletar_demo_fii() -> Tuple[List[RawOffer], List[RawDocument], Dict]:
    """Dataset deterministico para demonstracao do MVP FII sem rede externa."""
    ofertas = [
        _oferta(
            codigo="DEMO-BTLG11-13",
            ticker="BTLG11",
            emissor="BTG Pactual Logistica FII",
            segmento="Logistica",
            gestor="BTG Pactual Gestora",
            coordenador="BTG Pactual",
            patrimonio_mm=3800,
            dividend_yield=12.4,
            p_vp=0.98,
            preco_oferta=100.00,
            preco_tela=103.20,
            liquidez_diaria_mm=18.5,
            prazo_reserva_dias=18,
        ),
        _oferta(
            codigo="DEMO-KNCR11-08",
            ticker="KNCR11",
            emissor="Kinea Rendimentos Imobiliarios FII",
            segmento="Recebiveis",
            gestor="Kinea",
            coordenador="Itau BBA",
            patrimonio_mm=7200,
            dividend_yield=13.1,
            p_vp=1.01,
            preco_oferta=101.50,
            preco_tela=101.20,
            liquidez_diaria_mm=24.0,
            prazo_reserva_dias=12,
        ),
        _oferta(
            codigo="DEMO-XPLG11-09",
            ticker="XPLG11",
            emissor="XP Log FII",
            segmento="Logistica",
            gestor="XP Asset",
            coordenador="XP Investimentos",
            patrimonio_mm=3100,
            dividend_yield=10.8,
            p_vp=0.94,
            preco_oferta=98.00,
            preco_tela=100.40,
            liquidez_diaria_mm=12.2,
            prazo_reserva_dias=9,
        ),
        _oferta(
            codigo="DEMO-HGLG11-10",
            ticker="HGLG11",
            emissor="CSHG Logistica FII",
            segmento="Logistica",
            gestor="Credit Suisse Hedging-Griffo",
            coordenador="Banco Genial",
            patrimonio_mm=5200,
            dividend_yield=9.6,
            p_vp=1.07,
            preco_oferta=160.00,
            preco_tela=158.40,
            liquidez_diaria_mm=16.8,
            prazo_reserva_dias=6,
        ),
        _oferta(
            codigo="DEMO-MXRF11-07",
            ticker="MXRF11",
            emissor="Maxi Renda FII",
            segmento="Hibrido",
            gestor="XP Vista Asset",
            coordenador="XP Investimentos",
            patrimonio_mm=2600,
            dividend_yield=14.2,
            p_vp=1.03,
            preco_oferta=10.00,
            preco_tela=10.35,
            liquidez_diaria_mm=35.0,
            prazo_reserva_dias=22,
        ),
    ]

    macro = {
        "selic_atual": 14.75,
        "selic_proxima": 13.75,
        "ipca_12m": 4.39,
        "ipca_proximo_12m": 4.10,
        "igpm_12m": 0.62,
        "ptax_dolar": 5.12,
        "regime_mercado": "demo_fechamento_spreads",
        "curva_di": {1: 14.75, 3: 14.65, 6: 14.45, 12: 14.10, 24: 13.80, 36: 13.60},
        "focus": {"selic": [], "ipca": []},
    }
    return ofertas, [], macro


def _oferta(**kwargs) -> RawOffer:
    ticker = kwargs["ticker"]
    metadata = {
        "demo": True,
        "ticker": ticker,
        "segmento_fii": kwargs["segmento"],
        "gestor": kwargs["gestor"],
        "patrimonio_mm": kwargs["patrimonio_mm"],
        "dividend_yield": kwargs["dividend_yield"],
        "p_vp": kwargs["p_vp"],
        "preco_oferta": kwargs["preco_oferta"],
        "preco_tela": kwargs["preco_tela"],
        "liquidez_diaria_mm": kwargs["liquidez_diaria_mm"],
        "prazo_reserva_dias": kwargs["prazo_reserva_dias"],
        "evidencias": {
            "dividend_yield": f"Lamina demo {ticker}: yield esperado de {kwargs['dividend_yield']}% a.a.",
            "p_vp": f"Fonte demo B3/FII: P/VP de {kwargs['p_vp']}.",
            "preco_tela": f"Fonte demo mercado secundario: preco de tela R$ {kwargs['preco_tela']}.",
            "patrimonio_mm": f"Informe demo do fundo: patrimonio de R$ {kwargs['patrimonio_mm']} mi.",
        },
    }
    return RawOffer(
        codigo=kwargs["codigo"],
        fonte="demo_fii",
        produto="fii",
        emissor=kwargs["emissor"],
        indexador="IFIX/CDI",
        taxa_raw=f"DY esperado {kwargs['dividend_yield']}%",
        vencimento="",
        rating=None,
        coordenador=kwargs["coordenador"],
        volume_mm=kwargs["patrimonio_mm"],
        data_coleta=datetime.now(),
        url_origem=f"demo://ofertas/{ticker}",
        metadata=metadata,
    )
