from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .math_engine import calcular_premio_credito, calcular_urgency_score, to_tea
from .produto_map import LIQUIDEZ_POR_PRODUTO as PRODUTO_PESO_LIQUIDEZ
from .score import (
    AGENCIA_PESO,
    COORDENADOR_PESO,
    RATING_PONTOS,
    _derivados_meta,
    _float_from,
    _has_value,
    _meta,
    _operacional_pts,
    _percentual_para_pontos,
    _score_faixa,
    calcular_garantia_pontos,
    calcular_rating_pontos,
)

logger = logging.getLogger(__name__)

PESOS_RF = {
    "tea": 0.30,
    "oportunidade": 0.20,
    "rating": 0.15,
    "lastro": 0.10,
    "premio_secundario": 0.10,
    "urgencia": 0.05,
    "valor_minimo": 0.05,
    "incentivo_fiscal": 0.05,
}

LASTRO_PONTOS = {
    "real": 100,
    "fidejussoria": 70,
    "flutuante": 60,
    "pessoal": 50,
    "quirografaria": 30,
    "nao especificada": 20,
}

INCENTIVADOS = {"debenture incentivada", "lci", "lca", "cra", "cri"}

ISENTOS = {"lci", "lca", "cra", "cri"}


def _calcular_confianca_rf(criterio: str, oferta: dict, ctx: dict | None = None) -> dict:
    if criterio == "tea":
        is_estimada = oferta.get("is_taxa_estimada", False)
        tem_taxa = bool(oferta.get("taxa_raw")) or any(oferta.get(k) for k in ("taxa_cdi", "taxa_ipca", "taxa_pre"))
        if tem_taxa and not is_estimada:
            return {"nivel": "alta", "motivo": "Taxa extraída do prospecto definitivo", "fonte_primaria": "Prospecto CVM"}
        elif tem_taxa:
            return {"nivel": "media", "motivo": "Taxa estimada (não extraída do prospecto)", "fonte_primaria": "Estimativa"}
        return {"nivel": "baixa", "motivo": "Taxa não disponível no prospecto", "fonte_primaria": "N/A"}

    if criterio == "rating":
        rating = oferta.get("rating")
        agencia = oferta.get("agencia_rating", oferta.get("rating_agencia", ""))
        if rating and agencia:
            return {"nivel": "alta", "motivo": f"Rating {rating} por {agencia} no prospecto", "fonte_primaria": agencia}
        if rating:
            return {"nivel": "media", "motivo": f"Rating {rating} inferido de oferta similar do mesmo emissor", "fonte_primaria": "Estimativa"}
        return {"nivel": "baixa", "motivo": "Rating inferido de setor ou sem rating", "fonte_primaria": "N/A"}

    if criterio == "lastro":
        produto = (oferta.get("produto", "") or "").lower()
        tem_cnpj = bool(oferta.get("cnpj") or oferta.get("cnpj_emissor"))
        if produto in ("cri", "cra"):
            if tem_cnpj:
                return {"nivel": "alta", "motivo": "CNPJ do lastro disponível no prospecto", "fonte_primaria": "Prospecto CVM"}
            return {"nivel": "media", "motivo": "CRI/CRA sem CNPJ do lastro", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Produto não é CRI/CRA (não se aplica)", "fonte_primaria": "N/A"}

    if criterio == "premio_secundario":
        taxa_sec = oferta.get("taxa_secundario")
        if taxa_sec is not None:
            return {"nivel": "alta", "motivo": "Taxa ANBIMA secundário disponível e atualizada", "fonte_primaria": "ANBIMA"}
        return {"nivel": "baixa", "motivo": "Taxa ANBIMA indisponível ou desatualizada", "fonte_primaria": "N/A"}

    if criterio == "urgencia":
        prazo = oferta.get("prazo_reserva_dias")
        if prazo is not None and prazo > 0:
            return {"nivel": "alta", "motivo": f"Prazo de reserva de {prazo} dias explícito no prospecto", "fonte_primaria": "Prospecto CVM"}
        if prazo is not None:
            return {"nivel": "media", "motivo": "Prazo de reserva inferido da data de fim", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Sem informação de prazo de reserva", "fonte_primaria": "N/A"}

    if criterio == "oportunidade":
        score_atr = oferta.get("score_atratividade")
        campos = ["taxa_raw", "rating", "coordenador", "vencimento"]
        preenchidos = sum(1 for c in campos if oferta.get(c))
        if score_atr is not None and score_atr >= 70 and preenchidos >= 3:
            return {"nivel": "alta", "motivo": "Score quente com dados completos", "fonte_primaria": "Score RF"}
        if score_atr is not None and score_atr >= 40:
            return {"nivel": "media", "motivo": "Score morna com dados parciais", "fonte_primaria": "Score RF"}
        return {"nivel": "baixa", "motivo": "Score fria ou dados insuficientes", "fonte_primaria": "N/A"}

    if criterio == "valor_minimo":
        valor = oferta.get("valor_minimo") or oferta.get("ticket_minimo")
        if valor is not None:
            return {"nivel": "alta", "motivo": f"Valor mínimo de R$ {valor:,.2f} explícito no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Sem informação de valor mínimo", "fonte_primaria": "N/A"}

    if criterio == "incentivo_fiscal":
        produto = (oferta.get("produto", "") or "").lower()
        if produto in ISENTOS:
            return {"nivel": "alta", "motivo": "Produto isento de IR (LCI/LCA/CRI/CRA)", "fonte_primaria": "Legislação"}
        if "incentivada" in produto:
            return {"nivel": "media", "motivo": "Debênture incentivada", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Produto não incentivado", "fonte_primaria": "N/A"}

    return {"nivel": "baixa", "motivo": "Critério desconhecido", "fonte_primaria": "N/A"}


def _calcular_tea_score(
    oferta: Dict[str, Any],
    cdi_anual: Optional[float],
    ipca_anual: Optional[float],
) -> float:
    indexador = oferta.get("indexador", "")
    taxa = _float_from(oferta, "taxa_cdi", "taxa_ipca", "taxa_pre")
    if taxa is None:
        taxa_raw = oferta.get("taxa_raw")
        if taxa_raw:
            try:
                taxa = float(str(taxa_raw).replace("%", "").replace(",", "."))
            except (TypeError, ValueError):
                taxa = None
    if taxa is None:
        return 50
    tea = to_tea(indexador, taxa, cdi_anual or 0, ipca_anual or 0)
    if tea is None:
        return 50
    faixas = [(20, 100), (15, 85), (12, 70), (10, 55), (8, 40), (5, 25)]
    return _score_faixa(tea, faixas, default=50)


def _calcular_lastro_score(oferta: Dict[str, Any]) -> float:
    garantia = (oferta.get("garantias") or oferta.get("garantia") or "").lower()
    produto = (oferta.get("produto", "") or "").lower()
    if produto not in ("cri", "cra"):
        return 50
    for chave, pts in LASTRO_PONTOS.items():
        if chave in garantia:
            return pts
    lastro_pts = oferta.get("lastro_pts")
    if lastro_pts is not None:
        return float(lastro_pts)
    return 30


def _calcular_premio_secundario(
    oferta: Dict[str, Any],
    tea: Optional[float] = None,
    taxa_secundario: Optional[float] = None,
) -> float:
    if taxa_secundario is None or tea is None:
        return 50
    premio = tea - taxa_secundario
    if premio > 2:
        return 100
    if premio > 1:
        return 80
    if premio > 0:
        return 60
    if premio > -1:
        return 30
    return 10


def _calcular_incentivo_fiscal(oferta: Dict[str, Any]) -> float:
    produto = (oferta.get("produto", "") or "").lower()
    if any(inc in produto for inc in INCENTIVADOS):
        return 100
    return 0


def calcular_score_rf(
    oferta: Dict[str, Any],
    normalizado: Optional[Dict[str, Any]] = None,
    contexto_macro: Optional[Dict[str, Any]] = None,
    taxa_estimada: bool = True,
) -> Dict[str, Any]:
    cdi_anual = None
    ipca_anual = None
    if contexto_macro:
        cdi_anual = contexto_macro.get("selic_atual") or contexto_macro.get("cdi_atual")
        ipca_anual = contexto_macro.get("ipca_12m")

    tea_pts = _calcular_tea_score(oferta, cdi_anual, ipca_anual)
    rating_str = oferta.get("rating")
    agencia_rating = oferta.get("agencia_rating", oferta.get("rating_agencia", ""))
    rating_pts = calcular_rating_pontos(rating_str, agencia_rating)
    lastro_pts = _calcular_lastro_score(oferta)

    tea = to_tea(
        oferta.get("indexador", ""),
        _float_from(oferta, "taxa_cdi", "taxa_ipca", "taxa_pre") or 0,
        cdi_anual or 0,
        ipca_anual or 0,
    )
    premio_sec_pts = _calcular_premio_secundario(oferta, tea)

    prazo_reserva = oferta.get("prazo_reserva_dias")
    urgency_pts = calcular_urgency_score(
        prazo_reserva,
        oferta.get("score_atratividade"),
    )

    valor_min = oferta.get("valor_minimo") or oferta.get("ticket_minimo")
    valor_pts = _score_faixa(valor_min, [(10000, 100), (50000, 80), (100000, 60), (500000, 40)]) if valor_min else 50

    incentivo_pts = _calcular_incentivo_fiscal(oferta)

    timing_pts = 50.0
    if contexto_macro:
        selic = contexto_macro.get("selic_atual")
        ipca = contexto_macro.get("ipca_12m")
        regime = contexto_macro.get("regime_mercado", "")
        if selic and ipca:
            juro_real = selic - ipca
            if juro_real > 6:
                timing_pts = 70
            elif juro_real > 4:
                timing_pts = 60
            elif juro_real > 2:
                timing_pts = 50
            else:
                timing_pts = 30
        if "acomodacao" in regime or "afrouxamento" in regime:
            timing_pts = min(timing_pts + 15, 100)
        elif "aperto" in regime:
            timing_pts = max(timing_pts - 10, 0)

    score_total = (
        tea_pts * PESOS_RF["tea"]
        + rating_pts * PESOS_RF["rating"]
        + lastro_pts * PESOS_RF["lastro"]
        + premio_sec_pts * PESOS_RF["premio_secundario"]
        + urgency_pts * PESOS_RF["urgencia"]
        + valor_pts * PESOS_RF["valor_minimo"]
        + incentivo_pts * PESOS_RF["incentivo_fiscal"]
    )

    taxa_observada = bool(oferta.get("taxa_raw"))
    spread = None
    if normalizado:
        spread = normalizado.get("spread_bps")
        if normalizado.get("taxa_observada"):
            taxa_observada = True

    confidence = 1.0
    if not oferta.get("codigo"):
        confidence -= 0.2
    if not taxa_observada:
        confidence -= 0.45
    if oferta.get("is_taxa_estimada") or oferta.get("is_spread_estimado"):
        confidence -= 0.3
    if not oferta.get("vencimento"):
        confidence -= 0.3
    if not rating_str:
        confidence -= 0.10
    if not oferta.get("coordenador"):
        confidence -= 0.05
    confidence = min(1.0, max(0.0, confidence))

    if not taxa_observada or oferta.get("is_taxa_estimada"):
        score_total = min(score_total, 25.0)
    if confidence < 0.4:
        score_total = min(score_total, 40.0)

    criterios_conf = {
        "tea": _calcular_confianca_rf("tea", oferta, contexto_macro),
        "rating": _calcular_confianca_rf("rating", oferta, contexto_macro),
        "lastro": _calcular_confianca_rf("lastro", oferta, contexto_macro),
        "premio_secundario": _calcular_confianca_rf("premio_secundario", oferta, contexto_macro),
        "urgencia": _calcular_confianca_rf("urgencia", oferta, contexto_macro),
        "oportunidade": _calcular_confianca_rf("oportunidade", oferta, contexto_macro),
        "valor_minimo": _calcular_confianca_rf("valor_minimo", oferta, contexto_macro),
        "incentivo_fiscal": _calcular_confianca_rf("incentivo_fiscal", oferta, contexto_macro),
    }

    niveis = [c["nivel"] for c in criterios_conf.values()]
    if "baixa" in niveis:
        qualidade_dados_agregada = "baixa"
    elif "media" in niveis:
        qualidade_dados_agregada = "media"
    else:
        qualidade_dados_agregada = "alta"

    if taxa_estimada:
        score_total = round(score_total * 0.95, 1)
        if qualidade_dados_agregada == "alta":
            qualidade_dados_agregada = "media"

    decomposicao = {
        "tea": {
            "valor": tea_pts,
            "peso": PESOS_RF["tea"],
            "contribuicao": round(tea_pts * PESOS_RF["tea"], 1),
            "confianca": criterios_conf["tea"],
        },
        "rating": {
            "valor": rating_pts,
            "peso": PESOS_RF["rating"],
            "contribuicao": round(rating_pts * PESOS_RF["rating"], 1),
            "confianca": criterios_conf["rating"],
        },
        "lastro": {
            "valor": lastro_pts,
            "peso": PESOS_RF["lastro"],
            "contribuicao": round(lastro_pts * PESOS_RF["lastro"], 1),
            "confianca": criterios_conf["lastro"],
        },
        "premio_secundario": {
            "valor": premio_sec_pts,
            "peso": PESOS_RF["premio_secundario"],
            "contribuicao": round(premio_sec_pts * PESOS_RF["premio_secundario"], 1),
            "confianca": criterios_conf["premio_secundario"],
        },
        "urgencia": {
            "valor": urgency_pts,
            "peso": PESOS_RF["urgencia"],
            "contribuicao": round(urgency_pts * PESOS_RF["urgencia"], 1),
            "confianca": criterios_conf["urgencia"],
        },
        "oportunidade": {
            "valor": 0.0,
            "peso": PESOS_RF["oportunidade"],
            "contribuicao": 0.0,
            "confianca": criterios_conf["oportunidade"],
        },
        "valor_minimo": {
            "valor": valor_pts,
            "peso": PESOS_RF["valor_minimo"],
            "contribuicao": round(valor_pts * PESOS_RF["valor_minimo"], 1),
            "confianca": criterios_conf["valor_minimo"],
        },
        "incentivo_fiscal": {
            "valor": incentivo_pts,
            "peso": PESOS_RF["incentivo_fiscal"],
            "contribuicao": round(incentivo_pts * PESOS_RF["incentivo_fiscal"], 1),
            "confianca": criterios_conf["incentivo_fiscal"],
        },
        "timing": round(timing_pts, 1),
    }

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence, 2),
        "qualidade_dados": qualidade_dados_agregada,
        "decomposicao": decomposicao,
        "componentes": {
            "tea_pts": tea_pts,
            "rating_pts": rating_pts,
            "lastro_pts": lastro_pts,
            "premio_secundario_pts": premio_sec_pts,
            "urgencia_pts": urgency_pts,
            "valor_minimo_pts": valor_pts,
            "incentivo_fiscal_pts": incentivo_pts,
        },
        "tipo_score": "rf",
        "spread_bps": spread,
        "rating": rating_str,
        "taxa_observada": taxa_observada,
        "pesos_usados": PESOS_RF,
        "taxa_estimada": taxa_estimada,
    }
