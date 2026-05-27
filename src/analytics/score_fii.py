from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .math_engine import normalizar_por_percentil

logger = logging.getLogger(__name__)

PESOS_FII_EMISSAO = {
    "tamanho_emissao": 0.15,
    "score_gestora": 0.25,
    "taxa_adm": 0.25,
    "premio_desconto_vp": 0.20,
    "custos_distribuicao": 0.15,
}

GESTORAS_TOP = {
    "btg pactual": 100, "kinea": 95, "cshg": 95, "xp gestao": 90,
    "itau asset": 90, "bradesco asset": 85, "santander asset": 80,
    "credit suisse hedging": 90, "rio bravo": 80, "trx gestao": 75,
    "vinci partners": 85, "guardian gestao": 75, "bloomberg": 70,
    "bandeira gestao": 70, "hsi gestao": 70,
}

SEGMENTO_PESO = {
    "lajes corporativas": 1.0, "logistica": 1.0, "shoppings": 0.95,
    "residencial": 0.90, "hospitalar": 0.85, "educacional": 0.85,
    "híbrido": 0.80, "papel": 0.75, "fundo de fundos": 0.70,
    "fiagro": 0.80,
}


def _calcular_confianca_fii(criterio: str, oferta: dict, ctx: dict | None = None) -> dict:
    if criterio == "tamanho_emissao":
        volume = oferta.get("volume_mm") or (ctx or {}).get("volume_mm")
        if volume is not None:
            return {"nivel": "alta", "motivo": f"Volume de R$ {volume} MM no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Volume estimado do setor ou não disponível", "fonte_primaria": "N/A"}

    if criterio == "score_gestora":
        gestor = oferta.get("gestor") or (ctx or {}).get("gestor")
        if gestor:
            return {"nivel": "alta", "motivo": f"Gestora {gestor} identificada com dados completos", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Gestora não identificada ou dados insuficientes", "fonte_primaria": "N/A"}

    if criterio == "taxa_adm":
        taxa = oferta.get("taxa_adm") or (ctx or {}).get("taxa_adm")
        if taxa is not None:
            return {"nivel": "alta", "motivo": f"Taxa de administração de {taxa}% aa no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Taxa de administração estimada do segmento", "fonte_primaria": "N/A"}

    if criterio == "premio_desconto_vp":
        preco = oferta.get("preco_oferta")
        vp = oferta.get("p_vp")
        if preco and vp:
            return {"nivel": "alta", "motivo": "P/VP atualizado do Fundamentus", "fonte_primaria": "Fundamentus"}
        return {"nivel": "baixa", "motivo": "P/VP estimado ou não disponível", "fonte_primaria": "N/A"}

    if criterio == "custos_distribuicao":
        taxa_est = oferta.get("taxa_estruturacao")
        taxa_dist = oferta.get("taxa_distribuicao")
        if taxa_est is not None and taxa_dist is not None:
            return {"nivel": "alta", "motivo": "Custos de distribuição detalhados no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Custos de distribuição estimados", "fonte_primaria": "N/A"}

    return {"nivel": "baixa", "motivo": "Critério desconhecido", "fonte_primaria": "N/A"}


def _tamanho_emissao_score(
    volume_mm: Optional[float],
    distribuicao: Optional[List[float]] = None,
) -> float:
    if volume_mm is None:
        return 50
    if distribuicao:
        return normalizar_por_percentil(volume_mm, distribuicao)
    if volume_mm >= 1000:
        return 100
    if volume_mm >= 500:
        return 85
    if volume_mm >= 300:
        return 70
    if volume_mm >= 100:
        return 50
    if volume_mm >= 50:
        return 30
    return 15


def _score_gestora(gestor: Optional[str], historico_emissoes: Optional[List] = None) -> float:
    if not gestor:
        return 50
    g = gestor.lower().strip()
    for chave, pts in GESTORAS_TOP.items():
        if chave in g or g in chave:
            return pts
    return 50


def _taxa_adm_score(taxa_adm: Optional[float]) -> float:
    if taxa_adm is None:
        return 50
    if taxa_adm <= 0.8:
        return 100
    if taxa_adm <= 1.0:
        return 80
    if taxa_adm <= 1.2:
        return 60
    if taxa_adm <= 1.5:
        return 40
    return 20


def _premio_desconto_vp_score(preco_emissao: Optional[float], vp_cota: Optional[float]) -> float:
    if not preco_emissao or not vp_cota or vp_cota <= 0:
        return 50
    delta = (preco_emissao - vp_cota) / vp_cota
    if delta < -0.05:
        return 100
    if delta < -0.02:
        return 85
    if delta <= 0.02:
        return 60
    if delta <= 0.05:
        return 40
    return 20


def _custos_distribuicao_score(oferta: Dict[str, Any]) -> float:
    taxa_estruturacao = oferta.get("taxa_estruturacao")
    taxa_distribuicao = oferta.get("taxa_distribuicao")
    volume = oferta.get("volume_mm")
    if taxa_estruturacao is not None and taxa_distribuicao is not None and volume and volume > 0:
      custos_pct = (taxa_estruturacao + taxa_distribuicao) / volume
    else:
      custos_pct = None
    if custos_pct is None:
        return 50
    if custos_pct < 0.03:
        return 100
    if custos_pct < 0.05:
        return 75
    if custos_pct < 0.08:
        return 50
    return 25


SEGMENT_DY_MEDIAN: dict[str, float] = {
    "lajes corporativas": 8.5, "logistica": 9.0, "shoppings": 8.0,
    "residencial": 8.5, "hospitalar": 9.5, "educacional": 9.0,
    "hibrido": 8.0, "papel": 10.0, "fundo de fundos": 9.5,
    "fiagro": 10.0,
}


def _segment_median_dy(segmento: Optional[str]) -> float:
    if not segmento:
        return 9.0
    return SEGMENT_DY_MEDIAN.get(segmento.lower().strip(), 9.0)


def calcular_score_fii_emissao(
    oferta: Dict[str, Any],
    dados_fii: Optional[Dict[str, Any]] = None,
    distribuicao_volumes: Optional[List[float]] = None,
    taxa_estimada: bool = True,
    fundamentus_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    volume_mm = oferta.get("volume_mm") or (dados_fii or {}).get("volume_mm")
    gestor = oferta.get("gestor") or (dados_fii or {}).get("gestor")
    taxa_adm = oferta.get("taxa_adm") or (dados_fii or {}).get("taxa_adm")
    preco_emissao = oferta.get("preco_oferta")
    vp_cota = oferta.get("p_vp")

    segmento = None
    dividend_yield = None
    patrimonio_liq_mm = None

    if fundamentus_data:
        if fundamentus_data.get("p_vp") is not None:
            vp_cota = fundamentus_data["p_vp"]
        segmento = fundamentus_data.get("segmento") or segmento
        dividend_yield = fundamentus_data.get("dividend_yield")
        patrimonio_liq_mm = fundamentus_data.get("patrimonio_liquido")
        if patrimonio_liq_mm is not None:
            patrimonio_liq_mm = patrimonio_liq_mm / 1_000_000

    if not preco_emissao:
        preco_emissao = (dados_fii or {}).get("preco_oferta")

    tamanho_pts = _tamanho_emissao_score(volume_mm, distribuicao_volumes)
    gestora_pts = _score_gestora(gestor)
    taxa_adm_pts = _taxa_adm_score(taxa_adm)
    premio_vp_pts = _premio_desconto_vp_score(preco_emissao, vp_cota)
    custos_pts = _custos_distribuicao_score(oferta)

    bonus_dy = 0
    if dividend_yield is not None and segmento:
        mediana = _segment_median_dy(segmento)
        if dividend_yield > mediana:
            bonus_dy = 5

    score_total = (
        tamanho_pts * PESOS_FII_EMISSAO["tamanho_emissao"]
        + gestora_pts * PESOS_FII_EMISSAO["score_gestora"]
        + taxa_adm_pts * PESOS_FII_EMISSAO["taxa_adm"]
        + premio_vp_pts * PESOS_FII_EMISSAO["premio_desconto_vp"]
        + custos_pts * PESOS_FII_EMISSAO["custos_distribuicao"]
        + bonus_dy
    )

    confidence = 0.8
    if not volume_mm:
        confidence -= 0.15
    if not gestor:
        confidence -= 0.1
    if not taxa_adm:
        confidence -= 0.15
    if not preco_emissao or not vp_cota:
        confidence -= 0.1
    confidence = min(1.0, max(0.0, confidence))

    criterios_conf_map = {
        "tamanho_emissao": _calcular_confianca_fii("tamanho_emissao", oferta, dados_fii),
        "score_gestora": _calcular_confianca_fii("score_gestora", oferta, dados_fii),
        "taxa_adm": _calcular_confianca_fii("taxa_adm", oferta, dados_fii),
        "premio_desconto_vp": _calcular_confianca_fii("premio_desconto_vp", oferta, dados_fii),
        "custos_distribuicao": _calcular_confianca_fii("custos_distribuicao", oferta, dados_fii),
    }

    niveis = [c["nivel"] for c in criterios_conf_map.values()]
    if "baixa" in niveis:
        qualidade_dados_agregada = "baixa"
    elif "media" in niveis:
        qualidade_dados_agregada = "media"
    else:
        qualidade_dados_agregada = "alta"

    decomposicao = {
        "tamanho_emissao": {
            "valor": tamanho_pts,
            "peso": PESOS_FII_EMISSAO["tamanho_emissao"],
            "contribuicao": round(tamanho_pts * PESOS_FII_EMISSAO["tamanho_emissao"], 1),
            "confianca": criterios_conf_map["tamanho_emissao"],
        },
        "score_gestora": {
            "valor": gestora_pts,
            "peso": PESOS_FII_EMISSAO["score_gestora"],
            "contribuicao": round(gestora_pts * PESOS_FII_EMISSAO["score_gestora"], 1),
            "confianca": criterios_conf_map["score_gestora"],
        },
        "taxa_adm": {
            "valor": taxa_adm_pts,
            "peso": PESOS_FII_EMISSAO["taxa_adm"],
            "contribuicao": round(taxa_adm_pts * PESOS_FII_EMISSAO["taxa_adm"], 1),
            "confianca": criterios_conf_map["taxa_adm"],
        },
        "premio_desconto_vp": {
            "valor": premio_vp_pts,
            "peso": PESOS_FII_EMISSAO["premio_desconto_vp"],
            "contribuicao": round(premio_vp_pts * PESOS_FII_EMISSAO["premio_desconto_vp"], 1),
            "confianca": criterios_conf_map["premio_desconto_vp"],
        },
        "custos_distribuicao": {
            "valor": custos_pts,
            "peso": PESOS_FII_EMISSAO["custos_distribuicao"],
            "contribuicao": round(custos_pts * PESOS_FII_EMISSAO["custos_distribuicao"], 1),
            "confianca": criterios_conf_map["custos_distribuicao"],
        },
    }

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence, 2),
        "qualidade_dados": qualidade_dados_agregada,
        "decomposicao": decomposicao,
        "componentes": {
            "tamanho_emissao_pts": tamanho_pts,
            "gestora_pts": gestora_pts,
            "taxa_adm_pts": taxa_adm_pts,
            "premio_desconto_vp_pts": premio_vp_pts,
            "custos_distribuicao_pts": custos_pts,
        },
        "tipo_score": "fii_emissao",
        "pesos_usados": PESOS_FII_EMISSAO,
        "fii_metricas": {
            "volume_mm": volume_mm,
            "gestor": gestor,
            "taxa_adm": taxa_adm,
            "preco_emissao": preco_emissao,
            "vp_cota": vp_cota,
        },
    }

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence, 2),
        "qualidade_dados": qualidade,
        "taxa_estimada": taxa_estimada,
        "decomposicao": decomposicao,
        "componentes": {
            "tamanho_emissao_pts": tamanho_pts,
            "gestora_pts": gestora_pts,
            "taxa_adm_pts": taxa_adm_pts,
            "premio_desconto_vp_pts": premio_vp_pts,
            "custos_distribuicao_pts": custos_pts,
        },
        "tipo_score": "fii_emissao",
        "pesos_usados": PESOS_FII_EMISSAO,
        "fii_metricas": {
            "volume_mm": volume_mm,
            "gestor": gestor,
            "taxa_adm": taxa_adm,
            "preco_emissao": preco_emissao,
            "vp_cota": vp_cota,
            "segmento": segmento,
            "dividend_yield": dividend_yield,
            "patrimonio_liq_mm": patrimonio_liq_mm,
            "bonus_dy": bonus_dy,
        },
    }
