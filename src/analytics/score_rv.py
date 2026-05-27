from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .math_engine import normalizar_por_percentil

logger = logging.getLogger(__name__)

PESOS_RV_BASE = {
    "tamanho": 0.10,
    "coordenador": 0.20,
    "amplitude_preco": 0.15,
    "lockup": 0.10,
    "excess_return_setor": 0.20,
}

PESOS_RV_FO = {
    "desconto_tela": 0.125,
    "diluicao": 0.125,
}

COORDENADOR_SCORE = {
    "btg": 100, "xp": 95, "itau": 90, "bradesco": 85,
    "santander": 80, "genial": 70, "citibank": 75, "morgan stanley": 85,
    "goldman sachs": 85, "credit suisse": 80, "ubs": 80,
}


def _calcular_confianca_rv(criterio: str, oferta: dict, ctx: dict | None = None) -> dict:
    if criterio == "tamanho":
        volume = oferta.get("volume_mm")
        if volume is not None:
            return {"nivel": "alta", "motivo": f"Volume de R$ {volume} MM explícito no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Volume estimado do setor", "fonte_primaria": "N/A"}

    if criterio == "coordenador":
        coord = oferta.get("coordenador", "")
        if coord:
            return {"nivel": "alta", "motivo": f"Coordenador {coord} identificado no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Coordenador inferido ou não disponível", "fonte_primaria": "N/A"}

    if criterio == "amplitude_preco":
        preco_min = oferta.get("preco_min")
        preco_max = oferta.get("preco_max")
        if preco_min and preco_max:
            return {"nivel": "alta", "motivo": "Preço mínimo e máximo no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Sem faixa de preço disponível", "fonte_primaria": "N/A"}

    if criterio == "lockup":
        lockup = oferta.get("lockup_dias")
        if lockup is not None:
            return {"nivel": "alta", "motivo": f"Lock-up de {lockup} dias explícito no prospecto", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Sem lock-up explícito no prospecto", "fonte_primaria": "N/A"}

    if criterio == "excess_return_setor":
        return {"nivel": "baixa", "motivo": "Dados BRAPI não disponíveis para cálculo", "fonte_primaria": "N/A"}

    if criterio == "desconto_tela":
        preco_oferta = oferta.get("preco_oferta")
        preco_tela = oferta.get("preco_tela")
        if preco_oferta and preco_tela:
            return {"nivel": "alta", "motivo": "Preço de oferta e de tela disponíveis no mercado", "fonte_primaria": "Mercado"}
        return {"nivel": "baixa", "motivo": "Dados de preço incompletos", "fonte_primaria": "N/A"}

    if criterio == "diluicao":
        qtd_oferta = oferta.get("quantidade_ofertada")
        qtd_exist = oferta.get("quantidade_existente")
        if qtd_oferta and qtd_exist:
            return {"nivel": "alta", "motivo": "Quantidades de oferta e existente disponíveis", "fonte_primaria": "Prospecto CVM"}
        return {"nivel": "baixa", "motivo": "Dados de diluição incompletos", "fonte_primaria": "N/A"}

    return {"nivel": "baixa", "motivo": "Critério desconhecido", "fonte_primaria": "N/A"}


def _tamanho_percentil(volume_mm: Optional[float], distribuicao: Optional[List[float]] = None) -> float:
    if volume_mm is None:
        return 50
    if distribuicao:
        return normalizar_por_percentil(volume_mm, distribuicao)
    if volume_mm >= 1000:
        return 100
    if volume_mm >= 500:
        return 80
    if volume_mm >= 200:
        return 60
    if volume_mm >= 50:
        return 40
    return 20


def _coordenador_score(coordenador: str) -> float:
    if not coordenador:
        return 50
    for chave, pts in COORDENADOR_SCORE.items():
        if chave in coordenador.lower():
            return pts
    return 50


def _amplitude_preco_score(preco_min: Optional[float], preco_max: Optional[float]) -> float:
    if not preco_min or not preco_max or preco_min <= 0:
        return 50
    amplitude = (preco_max - preco_min) / preco_min
    if amplitude < 0.05:
        return 100
    if amplitude < 0.10:
        return 80
    if amplitude < 0.20:
        return 60
    if amplitude < 0.30:
        return 40
    return 20


def _lockup_score(lockup_dias: Optional[int]) -> float:
    if lockup_dias is None:
        return 50
    if lockup_dias >= 180:
        return 100
    if lockup_dias >= 90:
        return 75
    if lockup_dias >= 30:
        return 50
    return 25


def _excess_return_setor_score(oferta: Dict[str, Any], dados_mercado: Optional[Dict] = None) -> float:
    return 50


def _desconto_tela_score(preco_oferta: Optional[float], preco_tela: Optional[float]) -> Optional[float]:
    if not preco_oferta or not preco_tela or preco_tela <= 0:
        return None
    desconto = (preco_tela - preco_oferta) / preco_tela
    if desconto < 0:
        return 25
    if desconto < 0.03:
        return 50
    if desconto < 0.08:
        return 100
    return 50


def _diluicao_score(qtd_ofertada: Optional[float], qtd_existente: Optional[float]) -> Optional[float]:
    if not qtd_ofertada or not qtd_existente or qtd_existente <= 0:
        return None
    diluicao = qtd_ofertada / qtd_existente
    if diluicao < 0.15:
        return 100
    if diluicao < 0.30:
        return 60
    return 20


def calcular_score_rv(
    oferta: Dict[str, Any],
    dados_mercado: Optional[Dict[str, Any]] = None,
    distribuicao_volumes: Optional[List[float]] = None,
    taxa_estimada: bool = True,
) -> Dict[str, Any]:
    tipo = (oferta.get("tipo_oferta", "") or "").upper()
    is_follow_on = tipo == "FOLLOW_ON"

    tamanho_pts = _tamanho_percentil(oferta.get("volume_mm"), distribuicao_volumes)
    coord_pts = _coordenador_score(oferta.get("coordenador", ""))
    amplitude_pts = _amplitude_preco_score(oferta.get("preco_min"), oferta.get("preco_max"))
    lockup_pts = _lockup_score(oferta.get("lockup_dias"))
    excess_pts = _excess_return_setor_score(oferta, dados_mercado)

    score_total = (
        tamanho_pts * PESOS_RV_BASE["tamanho"]
        + coord_pts * PESOS_RV_BASE["coordenador"]
        + amplitude_pts * PESOS_RV_BASE["amplitude_preco"]
        + lockup_pts * PESOS_RV_BASE["lockup"]
        + excess_pts * PESOS_RV_BASE["excess_return_setor"]
    )

    decomposicao_base = {
        "tamanho": {
            "valor": tamanho_pts,
            "peso": PESOS_RV_BASE["tamanho"],
            "contribuicao": round(tamanho_pts * PESOS_RV_BASE["tamanho"], 1),
            "confianca": _calcular_confianca_rv("tamanho", oferta, dados_mercado),
        },
        "coordenador": {
            "valor": coord_pts,
            "peso": PESOS_RV_BASE["coordenador"],
            "contribuicao": round(coord_pts * PESOS_RV_BASE["coordenador"], 1),
            "confianca": _calcular_confianca_rv("coordenador", oferta, dados_mercado),
        },
        "amplitude_preco": {
            "valor": amplitude_pts,
            "peso": PESOS_RV_BASE["amplitude_preco"],
            "contribuicao": round(amplitude_pts * PESOS_RV_BASE["amplitude_preco"], 1),
            "confianca": _calcular_confianca_rv("amplitude_preco", oferta, dados_mercado),
        },
        "lockup": {
            "valor": lockup_pts,
            "peso": PESOS_RV_BASE["lockup"],
            "contribuicao": round(lockup_pts * PESOS_RV_BASE["lockup"], 1),
            "confianca": _calcular_confianca_rv("lockup", oferta, dados_mercado),
        },
        "excess_return_setor": {
            "valor": excess_pts,
            "peso": PESOS_RV_BASE["excess_return_setor"],
            "contribuicao": round(excess_pts * PESOS_RV_BASE["excess_return_setor"], 1),
            "confianca": _calcular_confianca_rv("excess_return_setor", oferta, dados_mercado),
        },
    }

    pesoT = PESOS_RV_BASE["tamanho"] + PESOS_RV_BASE["coordenador"] + PESOS_RV_BASE["amplitude_preco"] + PESOS_RV_BASE["lockup"] + PESOS_RV_BASE["excess_return_setor"]

    criterios_conf = ["tamanho", "coordenador", "amplitude_preco", "lockup", "excess_return_setor"]

    if is_follow_on:
        desconto_pts = _desconto_tela_score(oferta.get("preco_oferta"), oferta.get("preco_tela"))
        diluicao_pts = _diluicao_score(oferta.get("quantidade_ofertada"), oferta.get("quantidade_existente"))
        if desconto_pts is not None:
            score_total += desconto_pts * PESOS_RV_FO["desconto_tela"]
            decomposicao_base["desconto_tela"] = {
                "valor": desconto_pts,
                "peso": PESOS_RV_FO["desconto_tela"],
                "contribuicao": round(desconto_pts * PESOS_RV_FO["desconto_tela"], 1),
                "confianca": _calcular_confianca_rv("desconto_tela", oferta, dados_mercado),
            }
            pesoT += PESOS_RV_FO["desconto_tela"]
            criterios_conf.append("desconto_tela")
        if diluicao_pts is not None:
            score_total += diluicao_pts * PESOS_RV_FO["diluicao"]
            decomposicao_base["diluicao"] = {
                "valor": diluicao_pts,
                "peso": PESOS_RV_FO["diluicao"],
                "contribuicao": round(diluicao_pts * PESOS_RV_FO["diluicao"], 1),
                "confianca": _calcular_confianca_rv("diluicao", oferta, dados_mercado),
            }
            pesoT += PESOS_RV_FO["diluicao"]
            criterios_conf.append("diluicao")

    confidence = 0.8
    if not oferta.get("coordenador"):
        confidence -= 0.2
    if not oferta.get("preco_min") or not oferta.get("preco_max"):
        confidence -= 0.15
    if not oferta.get("volume_mm"):
        confidence -= 0.1
    confidence = min(1.0, max(0.0, confidence))

    niveis = [decomposicao_base[c]["confianca"]["nivel"] for c in criterios_conf]
    if "baixa" in niveis:
        qualidade_dados_agregada = "baixa"
    elif "media" in niveis:
        qualidade_dados_agregada = "media"
    else:
        qualidade_dados_agregada = "alta"

    if pesoT > 0:
        score_total = score_total / pesoT * 100

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence, 2),
        "qualidade_dados": qualidade_dados_agregada,
        "decomposicao": decomposicao_base,
        "componentes": {
            "tamanho_pts": tamanho_pts,
            "coordenador_pts": coord_pts,
            "amplitude_preco_pts": amplitude_pts,
            "lockup_pts": lockup_pts,
            "excess_return_setor_pts": excess_pts,
        },
        "tipo_score": "rv",
        "is_follow_on": is_follow_on,
        "pesos_usados": {**PESOS_RV_BASE, **(PESOS_RV_FO if is_follow_on else {})},
    }

    pesoT = PESOS_RV_BASE["tamanho"] + PESOS_RV_BASE["coordenador"] + PESOS_RV_BASE["amplitude_preco"] + PESOS_RV_BASE["lockup"] + PESOS_RV_BASE["excess_return_setor"]

    if is_follow_on:
        desconto_pts = _desconto_tela_score(oferta.get("preco_oferta"), oferta.get("preco_tela"))
        diluicao_pts = _diluicao_score(oferta.get("quantidade_ofertada"), oferta.get("quantidade_existente"))
        if desconto_pts is not None:
            score_total += desconto_pts * PESOS_RV_FO["desconto_tela"]
            decomposicao_base["desconto_tela"] = round(desconto_pts * PESOS_RV_FO["desconto_tela"], 1)
            pesoT += PESOS_RV_FO["desconto_tela"]
        if diluicao_pts is not None:
            score_total += diluicao_pts * PESOS_RV_FO["diluicao"]
            decomposicao_base["diluicao"] = round(diluicao_pts * PESOS_RV_FO["diluicao"], 1)
            pesoT += PESOS_RV_FO["diluicao"]

    confidence = 0.8
    if not oferta.get("coordenador"):
        confidence -= 0.2
    if not oferta.get("preco_min") or not oferta.get("preco_max"):
        confidence -= 0.15
    if not oferta.get("volume_mm"):
        confidence -= 0.1
    confidence = min(1.0, max(0.0, confidence))

    qualidade = "alta" if confidence >= 0.8 else "media" if confidence >= 0.55 else "baixa"

    if pesoT > 0:
        score_total = score_total / pesoT * 100

    if taxa_estimada:
        score_total = round(score_total * 0.95, 1)
        if qualidade == "alta":
            qualidade = "media"

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence, 2),
        "qualidade_dados": qualidade,
        "taxa_estimada": taxa_estimada,
        "decomposicao": decomposicao_base,
        "componentes": {
            "tamanho_pts": tamanho_pts,
            "coordenador_pts": coord_pts,
            "amplitude_preco_pts": amplitude_pts,
            "lockup_pts": lockup_pts,
            "excess_return_setor_pts": excess_pts,
        },
        "tipo_score": "rv",
        "is_follow_on": is_follow_on,
        "pesos_usados": {**PESOS_RV_BASE, **(PESOS_RV_FO if is_follow_on else {})},
    }
