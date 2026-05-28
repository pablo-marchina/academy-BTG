from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Tuple

from ..db.engine import SessionLocal
from ..db.models import MacroDiaria, Oferta
from .math_engine import (
    calcular_premio_credito,
    calcular_urgency_score,
    interpolar_vertice_di,
    to_tea,
)

logger = logging.getLogger(__name__)


def _parsear_taxa(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    s = str(raw).strip()
    s = s.replace("%", "").replace(",", ".").replace(" ", "")
    for sep in ("+", "-", "–", "a", "a "):
        if sep in s and not s.startswith(sep):
            partes = s.split(sep, 1)
            if len(partes) == 2:
                try:
                    return float(partes[1])
                except ValueError:
                    continue
    try:
        return float(s)
    except ValueError:
        return None


class DriverXAI:
    def __init__(
        self,
        nome: str,
        valor_bps: float,
        contribuicao_pct: float,
        confianca: Literal["alta", "media", "baixa"],
        fonte: str,
        url_fonte: Optional[str] = None,
        data_coleta: Optional[str] = None,
        amostra: Optional[int] = None,
    ):
        self.nome = nome
        self.valor_bps = valor_bps
        self.contribuicao_pct = contribuicao_pct
        self.confianca = confianca
        self.fonte = fonte
        self.url_fonte = url_fonte
        self.data_coleta = data_coleta
        self.amostra = amostra

    def to_dict(self) -> dict:
        return {
            "nome": self.nome,
            "valor_bps": round(self.valor_bps, 2),
            "contribuicao_pct": round(self.contribuicao_pct, 2),
            "confianca": self.confianca,
            "fonte": self.fonte,
            "url_fonte": self.url_fonte,
            "data_coleta": self.data_coleta,
            "amostra": self.amostra,
        }


class WaterfallDecomposition:
    def __init__(
        self,
        taxa_observada: float,
        taxa_base_curva: float,
        drivers: list[DriverXAI],
        residual_bps: float,
        confianca_agregada: Literal["alta", "media", "baixa"],
        taxa_estimada: bool = False,
    ):
        self.taxa_observada = taxa_observada
        self.taxa_base_curva = taxa_base_curva
        self.drivers = drivers
        self.residual_bps = residual_bps
        self.confianca_agregada = confianca_agregada
        self.taxa_estimada = taxa_estimada

    def to_dict(self) -> dict:
        return {
            "taxa_observada": round(self.taxa_observada, 2),
            "taxa_base_curva": round(self.taxa_base_curva, 2),
            "drivers": [d.to_dict() for d in self.drivers],
            "residual_bps": round(self.residual_bps, 2),
            "confianca_agregada": self.confianca_agregada,
            "taxa_estimada": self.taxa_estimada,
        }


def _get_macro_context() -> dict:
    session = SessionLocal()
    try:
        m = session.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
        if not m:
            return {}
        return {
            "selic_atual": m.selic_atual,
            "ipca_12m": m.ipca_12m,
            "curva_di": m.curva_di,
            "regime_mercado": m.regime_mercado,
            "data_coleta": m.data.isoformat() if m.data else None,
        }
    finally:
        session.close()


def _estimar_sentiment(emissor: str) -> Tuple[float, str]:
    try:
        from ..collectors.rss_news import buscar_noticias_emissor
        noticias = buscar_noticias_emissor(emissor, dias=30)
        if not noticias:
            return 0.0, "baixa"
        positivas = sum(1 for n in noticias if n.get("sentiment", 0) > 0.2)
        negativas = sum(1 for n in noticias if n.get("sentiment", 0) < -0.2)
        total = len(noticias)
        score = (positivas - negativas) / total if total else 0
        confianca = "alta" if total >= 20 else "media" if total >= 5 else "baixa"
        return round(score, 3), confianca
    except Exception as e:
        logger.warning(f"Erro ao buscar sentiment para {emissor}: {e}")
        return 0.0, "baixa"


def _get_curva_di_para_prazo(prazo_meses: Optional[float], curva_di: Optional[list]) -> Optional[float]:
    if not prazo_meses or not curva_di:
        return None
    prazo_dias = prazo_meses * 30
    return interpolar_vertice_di(prazo_dias, curva_di)


def _confianca_agregada(drivers: list[DriverXAI]) -> Literal["alta", "media", "baixa"]:
    if not drivers:
        return "baixa"
    pesos = {"alta": 1.0, "media": 0.6, "baixa": 0.3}
    score = sum(pesos.get(d.confianca, 0.3) for d in drivers) / len(drivers)
    if score >= 0.8:
        return "alta"
    if score >= 0.5:
        return "media"
    return "baixa"


def decompor_taxa_rf(
    oferta: Dict[str, Any],
    cdi_anual: Optional[float] = None,
    ipca_anual: Optional[float] = None,
    curva_di: Optional[list] = None,
) -> WaterfallDecomposition:
    macro = _get_macro_context()
    cdi = cdi_anual or macro.get("selic_atual")
    ipca = ipca_anual or macro.get("ipca_12m")
    curva = curva_di or macro.get("curva_di")
    data_coleta = macro.get("data_coleta")

    taxa_raw = oferta.get("taxa_raw")
    indexador = oferta.get("indexador", "")
    taxa_observada = _parsear_taxa(taxa_raw) if taxa_raw else None
    taxa_estimada = oferta.get("is_taxa_estimada", False)
    prazo_meses = oferta.get("prazo_meses")
    rating = oferta.get("rating")
    emissor = oferta.get("emissor", "")
    taxa_base = None

    if taxa_observada and cdi:
        taxa_base = to_tea(indexador, taxa_observada, cdi, ipca or 0)
    if taxa_base is None:
        taxa_base = 0.0

    curva_base = _get_curva_di_para_prazo(prazo_meses, curva)

    drivers = []

    if curva_base is not None:
        premio_prazo_valor = (curva_base * 0.3) if prazo_meses and prazo_meses > 24 else 0
        drivers.append(DriverXAI(
            nome="Curva DI Base",
            valor_bps=curva_base,
            contribuicao_pct=(curva_base / taxa_base * 100) if taxa_base else 0,
            confianca="alta",
            fonte="BCB SGS - Curva DI",
            url_fonte="https://api.bcb.gov.br/dados/serie",
            data_coleta=data_coleta,
        ))
        drivers.append(DriverXAI(
            nome="Prêmio de Prazo",
            valor_bps=premio_prazo_valor,
            contribuicao_pct=(premio_prazo_valor / taxa_base * 100) if taxa_base else 0,
            confianca="media" if prazo_meses else "baixa",
            fonte="BCB SGS + ANBIMA",
            url_fonte="https://data.anbima.com.br/api",
            data_coleta=data_coleta,
            amostra=1 if prazo_meses else None,
        ))
    else:
        drivers.append(DriverXAI(
            nome="Curva DI Base",
            valor_bps=0,
            contribuicao_pct=0,
            confianca="baixa",
            fonte="BCB SGS",
            data_coleta=data_coleta,
        ))

    premio_credito_valor = calcular_premio_credito(rating) * 0.5
    conf_premio = "alta" if rating else "baixa"
    drivers.append(DriverXAI(
        nome="Prêmio de Crédito",
        valor_bps=premio_credito_valor,
        contribuicao_pct=(premio_credito_valor / taxa_base * 100) if taxa_base else 0,
        confianca=conf_premio,
        fonte=f"ANBIMA Secundário{' / Rating: ' + rating if rating else ''}",
        url_fonte="https://data.anbima.com.br/api/cri/taxas-indicativas" if rating else None,
        data_coleta=data_coleta,
    ))

    from .sentiment import analisar_sentimento
    sent = analisar_sentimento(emissor)
    if sent and sent.get("score_agregado") is not None:
        score = sent["score_agregado"]
        valor_bps = score * 50
        drivers.append(DriverXAI(
            nome="Sentimento de Mercado",
            valor_bps=round(valor_bps, 2),
            contribuicao_pct=round(abs(valor_bps) / taxa_base * 100, 2) if taxa_base else 0,
            confianca=sent["confianca"],
            fonte=f"RSS News + CVM IPE · {sent['qtd_noticias'] + sent['qtd_fatos_relevantes']} docs",
            data_coleta=sent["data_analise"],
        ))
    else:
        drivers.append(DriverXAI(
            nome="Sentimento de Mercado",
            valor_bps=0,
            contribuicao_pct=0,
            confianca="baixa",
            fonte="RSS News + CVM IPE indisponivel",
            data_coleta=datetime.now().isoformat(),
            amostra=0,
        ))

    soma_drivers = sum(d.valor_bps for d in drivers)
    residual = round(taxa_base - soma_drivers, 2)

    if taxa_estimada or not taxa_observada:
        for d in drivers:
            if d.confianca == "alta":
                d.confianca = "media"

    conf_agregada = _confianca_agregada(drivers)
    if taxa_estimada:
        conf_agregada = "baixa"

    return WaterfallDecomposition(
        taxa_observada=taxa_base,
        taxa_base_curva=curva_base or 0,
        drivers=drivers,
        residual_bps=residual,
        confianca_agregada=conf_agregada,
        taxa_estimada=taxa_estimada or not taxa_observada,
    )


def decompor_atratividade_rv(
    oferta: Dict[str, Any],
    dados_mercado: Optional[Dict[str, Any]] = None,
) -> WaterfallDecomposition:
    preco_min = oferta.get("preco_min")
    preco_max = oferta.get("preco_max")
    volume_mm = oferta.get("volume_mm", 0)
    coordenador = oferta.get("coordenador", "")
    emissor = oferta.get("emissor", "")

    drivers = []

    faixa_amplitude = 0
    if preco_min and preco_max and preco_min > 0:
        faixa_amplitude = (preco_max - preco_min) / preco_min * 100
    amplitude_bps = min(faixa_amplitude * 5, 100)
    drivers.append(DriverXAI(
        nome="Amplitude da Faixa de Preço",
        valor_bps=amplitude_bps,
        contribuicao_pct=amplitude_bps / 5 if amplitude_bps else 0,
        confianca="alta" if preco_min and preco_max else "baixa",
        fonte="Prospecto Preliminar",
        data_coleta=datetime.now().isoformat(),
    ))

    score_coord_bps = 50
    coord_map = {"btg": 100, "xp": 90, "itau": 85, "bradesco": 80, "santander": 75, "genial": 60}
    for chave, pts in coord_map.items():
        if chave in coordenador.lower():
            score_coord_bps = pts
            break
    drivers.append(DriverXAI(
        nome="Score do Coordenador Líder",
        valor_bps=score_coord_bps,
        contribuicao_pct=score_coord_bps / 2,
        confianca="alta" if coordenador else "baixa",
        fonte="CVM R160 - Agregado por CNPJ",
        data_coleta=datetime.now().isoformat(),
    ))

    tamanho_bps = min(volume_mm / 10, 100) if volume_mm else 50
    drivers.append(DriverXAI(
        nome="Tamanho da Operação",
        valor_bps=tamanho_bps,
        contribuicao_pct=tamanho_bps / 3,
        confianca="alta" if volume_mm else "baixa",
        fonte="CVM R160",
        data_coleta=datetime.now().isoformat(),
    ))

    from .sentiment import analisar_sentimento
    sent = analisar_sentimento(emissor)
    if sent and sent.get("score_agregado") is not None:
        score = sent["score_agregado"]
        valor_bps = score * 50
        drivers.append(DriverXAI(
            nome="Sentimento de Mercado",
            valor_bps=round(valor_bps, 2),
            contribuicao_pct=0,
            confianca=sent["confianca"],
            fonte=f"RSS News + CVM IPE · {sent['qtd_noticias'] + sent['qtd_fatos_relevantes']} docs",
            data_coleta=sent["data_analise"],
        ))

    conf_agregada = _confianca_agregada(drivers)
    taxa_base = sum(d.valor_bps for d in drivers) / len(drivers) if drivers else 50

    return WaterfallDecomposition(
        taxa_observada=taxa_base,
        taxa_base_curva=50,
        drivers=drivers,
        residual_bps=round(taxa_base - 50, 2),
        confianca_agregada=conf_agregada,
        taxa_estimada=False,
    )


def decompor_emissao_fii(
    oferta: Dict[str, Any],
    dados_fii: Optional[Dict[str, Any]] = None,
) -> WaterfallDecomposition:
    patrimonio = oferta.get("patrimonio_mm", 0)
    dy = oferta.get("dividend_yield", 0)
    p_vp = oferta.get("p_vp", 1)
    liquidez = oferta.get("liquidez_diaria_mm", 0)
    gestor = oferta.get("gestor", "")
    segmento = oferta.get("segmento_fii", "")

    drivers = []

    tamanho_bps = min(patrimonio / 30, 100) if patrimonio else 50
    drivers.append(DriverXAI(
        nome="Tamanho do Fundo",
        valor_bps=tamanho_bps,
        contribuicao_pct=tamanho_bps / 3,
        confianca="alta" if patrimonio else "baixa",
        fonte="CVM Informe Mensal FII",
        data_coleta=datetime.now().isoformat(),
    ))

    dy_bps = min(dy * 5, 100) if dy else 50
    drivers.append(DriverXAI(
        nome="Dividend Yield",
        valor_bps=dy_bps,
        contribuicao_pct=dy_bps / 3,
        confianca="alta" if dy else "baixa",
        fonte="Fundamentus / Status Invest",
        data_coleta=datetime.now().isoformat(),
    ))

    pvp_bps = 50
    if p_vp:
        if p_vp <= 0.9:
            pvp_bps = 100
        elif p_vp <= 1.0:
            pvp_bps = 80
        elif p_vp <= 1.1:
            pvp_bps = 50
        else:
            pvp_bps = 20
    drivers.append(DriverXAI(
        nome="P/VP (Desconto/Prêmio)",
        valor_bps=pvp_bps,
        contribuicao_pct=pvp_bps / 3,
        confianca="alta" if p_vp else "baixa",
        fonte="BRAPI + Informe Mensal CVM",
        data_coleta=datetime.now().isoformat(),
    ))

    liquidez_bps = min(liquidez * 5, 100) if liquidez else 40
    drivers.append(DriverXAI(
        nome="Liquidez Diária",
        valor_bps=liquidez_bps,
        contribuicao_pct=liquidez_bps / 5,
        confianca="alta" if liquidez else "baixa",
        fonte="Fundamentus",
        data_coleta=datetime.now().isoformat(),
    ))

    gestor_bps = 50
    gestores_top = {"btg", "xp", "itau", "bradesco", "santander", "kinea", "csHG"}
    if gestor and any(g in gestor.lower() for g in gestores_top):
        gestor_bps = 85
    drivers.append(DriverXAI(
        nome="Qualidade do Gestor",
        valor_bps=gestor_bps,
        contribuicao_pct=gestor_bps / 5,
        confianca="media" if gestor else "baixa",
        fonte="CVM R160 + Histórico de Emissões",
        data_coleta=datetime.now().isoformat(),
    ))

    from .sentiment import analisar_sentimento
    sent = analisar_sentimento(oferta.get("emissor", ""))
    if sent and sent.get("score_agregado") is not None:
        score = sent["score_agregado"]
        valor_bps = score * 50
        drivers.append(DriverXAI(
            nome="Sentimento de Mercado",
            valor_bps=round(valor_bps, 2),
            contribuicao_pct=0,
            confianca=sent["confianca"],
            fonte=f"RSS News + CVM IPE · {sent['qtd_noticias'] + sent['qtd_fatos_relevantes']} docs",
            data_coleta=sent["data_analise"],
        ))

    conf_agregada = _confianca_agregada(drivers)
    taxa_base = sum(d.valor_bps for d in drivers) / len(drivers) if drivers else 50

    return WaterfallDecomposition(
        taxa_observada=taxa_base,
        taxa_base_curva=50,
        drivers=drivers,
        residual_bps=round(taxa_base - 50, 2),
        confianca_agregada=conf_agregada,
    )


def obter_xai_para_oferta(oferta: Dict[str, Any]) -> dict:
    produto = (oferta.get("produto", "") or "").lower()
    if produto == "fii" or oferta.get("segmento_fii"):
        return decompor_emissao_fii(oferta).to_dict()
    produto_rv = oferta.get("tipo_oferta", "")
    if produto_rv in ("IPO", "FOLLOW_ON", "RE_IPO"):
        return decompor_atratividade_rv(oferta).to_dict()
    return decompor_taxa_rf(oferta).to_dict()
