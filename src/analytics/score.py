from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from .produto_map import LIQUIDEZ_POR_PRODUTO as PRODUTO_PESO_LIQUIDEZ

logger = logging.getLogger(__name__)

PESOS = {
    "premio_curva": 0.22,
    "rating": 0.12,
    "garantia": 0.12,
    "liquidez": 0.05,
    "volume": 0.08,
    "lastro": 0.05,
    "issuer_presenca": 0.05,
    "duration": 0.05,
    "timing": 0.10,
    "origem": 0.08,
    "complexidade": 0.025,
    "prazo_reserva": 0.025,
    "rating_agencia": 0.05,
}

RATING_PONTOS = {
    "AAA": 100, "AA+": 95, "AA": 90, "AA-": 85,
    "A+": 80, "A": 75, "A-": 70,
    "BBB+": 65, "BBB": 60, "BBB-": 55,
    "BB+": 45, "BB": 40, "BB-": 35,
    "B+": 25, "B": 20, "B-": 15,
    "CCC": 5, "CC": 3, "C": 1, "D": 0,
}

GARANTIA_PONTOS = {
    "real": 100,
    "fidejussoria": 70,
    "flutuante": 60,
    "pessoal": 50,
    "quirografaria": 30,
    "": 20,
}

AGENCIA_PESO = {
    "s&p": 1.0, "standard & poor": 1.0, "moody": 0.95, "moody's": 0.95,
    "fitch": 0.95, "liberum": 0.85, "austin": 0.80,
}

COORDENADOR_PESO = {
    "btg": 100, "xp": 95, "itau": 90, "bradesco": 85,
    "santander": 80, "genial": 70,
}


PESOS_FII = {
    "yield": 0.22,
    "desconto_tela": 0.16,
    "p_vp": 0.14,
    "tamanho": 0.14,
    "liquidez": 0.12,
    "prazo_reserva": 0.08,
    "gestor": 0.06,
    "origem": 0.04,
    "qualidade": 0.04,
}


def _meta(oferta: Dict[str, Any]) -> dict:
    return oferta.get("metadata", {}) or {}


def _has_value(oferta: Dict[str, Any], key: str) -> bool:
    meta = _meta(oferta)
    return oferta.get(key) not in (None, "", [], {}) or meta.get(key) not in (None, "", [], {})


def _operacional_pts(oferta: Dict[str, Any], campos: list[str]) -> float:
    if not campos:
        return 0.0
    preenchidos = sum(1 for campo in campos if _has_value(oferta, campo))
    return round(preenchidos / len(campos) * 100, 2)


def _derivados_meta(oferta: Dict[str, Any]) -> dict:
    meta = _meta(oferta)
    derivados = meta.get("derivados") if isinstance(meta.get("derivados"), dict) else {}
    return derivados


def _dados_derivados_pts(oferta: Dict[str, Any]) -> float:
    derivados = _derivados_meta(oferta)
    if not derivados:
        return 0.0
    confiancas = [
        float(info.get("derivation_confidence") or 0)
        for info in derivados.values()
        if isinstance(info, dict)
    ]
    return round((sum(confiancas) / len(confiancas)) * 100, 2) if confiancas else 0.0


def _float_from(oferta: Dict[str, Any], *keys: str) -> Optional[float]:
    meta = _meta(oferta)
    for key in keys:
        value = oferta.get(key)
        if value in (None, ""):
            value = meta.get(key)
        if value in (None, ""):
            continue
        try:
            return float(str(value).replace("%", "").replace(",", "."))
        except (TypeError, ValueError):
            continue
    return None


def _score_faixa(valor: Optional[float], faixas: list[tuple[float, float]], default: float = 50) -> float:
    if valor is None:
        return default
    for limite, pontos in faixas:
        if valor >= limite:
            return pontos
    return 0


def _percentual_para_pontos(valor: Optional[float]) -> Optional[float]:
    if valor is None:
        return None
    return valor * 100 if 0 < valor <= 1 else valor


def calcular_score_fii(oferta: Dict[str, Any]) -> Dict[str, Any]:
    dy = _percentual_para_pontos(_float_from(oferta, "dividend_yield", "dy", "yield"))
    p_vp = _float_from(oferta, "p_vp", "pvp")
    patrimonio = _float_from(oferta, "patrimonio_mm", "patrimonio")
    liquidez = _float_from(oferta, "liquidez_diaria_mm", "liquidez_mm")
    preco_oferta = _float_from(oferta, "preco_oferta")
    preco_tela = _float_from(oferta, "preco_tela", "preco_mercado")
    desconto = _float_from(oferta, "desconto_premio_tela_pct")

    if desconto is None and preco_oferta and preco_tela:
        desconto = round((preco_tela - preco_oferta) / preco_tela * 100, 2)

    yield_pts = _score_faixa(dy, [(14, 100), (12, 85), (10, 70), (8, 55), (6, 40)], default=45)
    desconto_pts = _score_faixa(desconto, [(5, 100), (2, 80), (0, 55), (-3, 35)], default=50)

    if p_vp is None:
        pvp_pts = 50
    elif p_vp <= 0.90:
        pvp_pts = 100
    elif p_vp <= 1.00:
        pvp_pts = 80
    elif p_vp <= 1.08:
        pvp_pts = 55
    elif p_vp <= 1.15:
        pvp_pts = 35
    else:
        pvp_pts = 15

    tamanho_pts = _score_faixa(patrimonio, [(3000, 100), (1500, 85), (750, 70), (300, 50), (100, 30)], default=45)
    liquidez_pts = _score_faixa(liquidez, [(10, 100), (5, 85), (2, 65), (1, 45), (0.2, 25)], default=40)

    meta = _meta(oferta)
    prazo_reserva_dias = oferta.get("prazo_reserva_dias") or meta.get("prazo_reserva_dias")
    prazo_reserva_pts = _score_faixa(prazo_reserva_dias, [(21, 100), (14, 80), (7, 60), (3, 35), (1, 20)], default=50)

    operacional_pts = _operacional_pts(
        oferta,
        ["cnpj", "gestor", "administrador", "custodiante", "escriturador", "documentos_vinculados"],
    )
    gestor_pts = max(45, 55 + operacional_pts * 0.35) if oferta.get("gestor") or meta.get("gestor") else 45
    coordenador = oferta.get("coordenador", "") or ""
    origem_pts = 50
    for chave, pts in COORDENADOR_PESO.items():
        if chave in coordenador.lower():
            origem_pts = pts
            break

    campos_criticos = [dy, p_vp, patrimonio, liquidez, preco_oferta or preco_tela]
    preenchidos = sum(v is not None for v in campos_criticos)
    qualidade_financeira_pts = preenchidos / len(campos_criticos) * 100
    dados_derivados_pts = _dados_derivados_pts(oferta)
    qualidade_pts = round(qualidade_financeira_pts * 0.68 + operacional_pts * 0.22 + dados_derivados_pts * 0.10, 2)

    score_total = (
        yield_pts * PESOS_FII["yield"]
        + desconto_pts * PESOS_FII["desconto_tela"]
        + pvp_pts * PESOS_FII["p_vp"]
        + tamanho_pts * PESOS_FII["tamanho"]
        + liquidez_pts * PESOS_FII["liquidez"]
        + prazo_reserva_pts * PESOS_FII["prazo_reserva"]
        + gestor_pts * PESOS_FII["gestor"]
        + origem_pts * PESOS_FII["origem"]
        + qualidade_pts * PESOS_FII["qualidade"]
    )

    confidence = max(
        0.0,
        min(1.0, 0.35 + preenchidos * 0.12 + operacional_pts * 0.0015 + (0.1 if oferta.get("codigo") else 0)),
    )
    if preenchidos < 2:
        score_total = min(score_total, 45)
    derivados = _derivados_meta(oferta)
    if derivados and preenchidos >= 2:
        confidence -= min(0.12, len(derivados) * 0.01)
        confidence = min(1.0, max(0.0, confidence))

    decomposicao = {
        "yield": round(yield_pts * PESOS_FII["yield"], 1),
        "desconto_tela": round(desconto_pts * PESOS_FII["desconto_tela"], 1),
        "p_vp": round(pvp_pts * PESOS_FII["p_vp"], 1),
        "tamanho": round(tamanho_pts * PESOS_FII["tamanho"], 1),
        "liquidez": round(liquidez_pts * PESOS_FII["liquidez"], 1),
        "prazo_reserva": round(prazo_reserva_pts * PESOS_FII["prazo_reserva"], 1),
        "gestor": round(gestor_pts * PESOS_FII["gestor"], 1),
        "origem": round(origem_pts * PESOS_FII["origem"], 1),
        "qualidade": round(qualidade_pts * PESOS_FII["qualidade"], 1),
        "qualidade_operacional": round(operacional_pts, 1),
        "dados_derivados": round(dados_derivados_pts, 1),
    }

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence, 2),
        "qualidade_dados": "alta" if confidence >= 0.8 else "media" if confidence >= 0.55 else "baixa",
        "decomposicao": decomposicao,
        "componentes": {
            "premio_curva": yield_pts,
            "rating_pts": 0,
            "garantia_pts": 0,
            "liquidez_pts": liquidez_pts,
            "volume_pts": tamanho_pts,
            "lastro_pts": 0,
            "issuer_presenca_pts": gestor_pts,
            "duration_pts": 50,
            "timing_pts": prazo_reserva_pts,
            "origem_pts": origem_pts,
            "complexidade_pts": qualidade_pts,
            "prazo_reserva_pts": prazo_reserva_pts,
            "rating_agencia_pts": 0,
        },
        "spread_bps": None,
        "rating": oferta.get("rating"),
        "taxa_observada": dy is not None,
        "fii_metricas": {
            "dividend_yield": dy,
            "p_vp": p_vp,
            "patrimonio_mm": patrimonio,
            "liquidez_diaria_mm": liquidez,
            "desconto_premio_tela_pct": desconto,
        },
        "derivados_usados": sorted(_derivados_meta(oferta).keys()),
    }


def _normalizar_rating_por_agencia(rating_str: str, agencia: str = "") -> str:
    if not rating_str:
        return ""
    r = rating_str.upper().strip()
    ag = agencia.lower().strip()
    if "moody" in ag:
        mapa = {"AAA": "AAA", "AA": "AA", "A": "A", "BAA": "BBB", "BA": "BB", "B": "B", "CAA": "CCC", "CA": "CC", "C": "C", "D": "D"}
        for mk, mv in mapa.items():
            if r.startswith(mk):
                return mv
    return r


def calcular_rating_pontos(rating: Optional[str], agencia: str = "") -> float:
    if not rating:
        return 0
    r = _normalizar_rating_por_agencia(rating, agencia)
    for chave, pts in RATING_PONTOS.items():
        if r == chave or r.startswith(chave):
            return pts
    return 0


def calcular_garantia_pontos(garantia: str) -> float:
    g = garantia.lower().strip()
    for chave, pts in GARANTIA_PONTOS.items():
        if chave and chave in g:
            return pts
    return GARANTIA_PONTOS.get("", 20)


def calcular_score(
    oferta: Dict[str, Any],
    normalizado: Optional[Dict[str, Any]] = None,
    contexto_macro: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if (oferta.get("produto", "") or "").lower() == "fii":
        return calcular_score_fii(oferta)

    premio_curva = 0.0
    spread = None
    taxa_observada = bool(oferta.get("taxa_raw"))
    if normalizado:
        spread = normalizado.get("spread_bps")
        taxa_observada = bool(normalizado.get("taxa_observada", taxa_observada))

    if spread is not None and taxa_observada:
        if spread > 100:
            premio_curva = 100
        elif spread > 50:
            premio_curva = 80
        elif spread > 25:
            premio_curva = 60
        elif spread > 10:
            premio_curva = 40
        elif spread > 0:
            premio_curva = 20
        else:
            premio_curva = 0

    rating_str = oferta.get("rating")
    agencia_rating = oferta.get("agencia_rating", oferta.get("rating_agencia", ""))
    rating_pts = calcular_rating_pontos(rating_str, agencia_rating)
    agencia_mult = 1.0
    for nome_ag, mult in AGENCIA_PESO.items():
        if nome_ag in agencia_rating.lower():
            agencia_mult = mult
            break
    if not rating_str:
        agencia_mult = 1.0
    rating_agencia_pts = rating_pts * agencia_mult if rating_str else 50

    garantia = oferta.get("garantias") or oferta.get("garantia") or ""
    if not garantia:
        meta = oferta.get("metadata", {}) or {}
        garantia = meta.get("garantias", meta.get("garantia", ""))
    garantia_pts = calcular_garantia_pontos(garantia)

    produto = oferta.get("produto", "").lower()
    liquidez_pts = PRODUTO_PESO_LIQUIDEZ.get(produto, 50)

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

    coordenador = oferta.get("coordenador", "") or ""
    origem_pts = 50
    for chave, pts in COORDENADOR_PESO.items():
        if chave in coordenador.lower():
            origem_pts = pts
            break

    complexidade_pts = 80.0
    dados_operacionais_pts = _operacional_pts(
        oferta,
        [
            "cnpj",
            "coordenador",
            "administrador",
            "gestor",
            "custodiante",
            "escriturador",
            "documentos_vinculados",
            "regime_distribuicao",
            "mercado_negociacao",
        ],
    )
    dados_derivados_pts = _dados_derivados_pts(oferta)
    erro_count = len(oferta.get("erros", [])) if isinstance(oferta.get("erros"), list) else 0
    if not taxa_observada:
        complexidade_pts = 25
    if erro_count > 3:
        complexidade_pts = 40
    elif erro_count > 1:
        complexidade_pts = 60
    complexidade_pts = max(complexidade_pts, min(85.0, dados_operacionais_pts * 0.8 + dados_derivados_pts * 0.2))

    volume_mm = oferta.get("volume_mm")
    if volume_mm is not None:
        if volume_mm >= 500:
            volume_pts = 100
        elif volume_mm >= 200:
            volume_pts = 80
        elif volume_mm >= 100:
            volume_pts = 60
        elif volume_mm >= 50:
            volume_pts = 40
        elif volume_mm > 0:
            volume_pts = 20
        else:
            volume_pts = 0
    else:
        volume_pts = 50

    issuer_presenca_pts = oferta.get("issuer_presenca_pts")
    if issuer_presenca_pts is None:
        issuer_presenca_pts = 50

    lastro_pts = 30
    if "real" in garantia.lower():
        lastro_pts = 100
    elif "fidejussoria" in garantia.lower() or "flutuante" in garantia.lower():
        lastro_pts = 70
    elif garantia.strip():
        lastro_pts = 50
    if oferta.get("lastro_pts") is not None:
        lastro_pts = oferta["lastro_pts"]

    prazo_meses = oferta.get("prazo_meses")
    if normalizado:
        prazo_meses = normalizado.get("prazo_meses", prazo_meses)
    if prazo_meses is not None:
        if prazo_meses >= 120:
            duration_pts = 30
        elif prazo_meses >= 60:
            duration_pts = 50
        elif prazo_meses >= 36:
            duration_pts = 70
        elif prazo_meses >= 12:
            duration_pts = 90
        elif prazo_meses >= 3:
            duration_pts = 100
        else:
            duration_pts = 50
    else:
        duration_pts = oferta.get("duration_pts")
        if duration_pts is None:
            duration_pts = 50

    meta = _meta(oferta)
    prazo_reserva_dias = oferta.get("prazo_reserva_dias") or meta.get("prazo_reserva_dias")
    if prazo_reserva_dias is not None:
        if prazo_reserva_dias >= 30:
            prazo_reserva_pts = 100
        elif prazo_reserva_dias >= 14:
            prazo_reserva_pts = 80
        elif prazo_reserva_dias >= 7:
            prazo_reserva_pts = 60
        elif prazo_reserva_dias >= 3:
            prazo_reserva_pts = 40
        elif prazo_reserva_dias > 0:
            prazo_reserva_pts = 20
        else:
            prazo_reserva_pts = 0
    else:
        prazo_reserva_pts = oferta.get("prazo_reserva_pts")
        if prazo_reserva_pts is None:
            prazo_reserva_pts = 50

    score_total = (
        premio_curva * PESOS["premio_curva"]
        + rating_pts * PESOS["rating"]
        + garantia_pts * PESOS["garantia"]
        + liquidez_pts * PESOS["liquidez"]
        + volume_pts * PESOS["volume"]
        + lastro_pts * PESOS["lastro"]
        + issuer_presenca_pts * PESOS["issuer_presenca"]
        + duration_pts * PESOS["duration"]
        + timing_pts * PESOS["timing"]
        + origem_pts * PESOS["origem"]
        + complexidade_pts * PESOS["complexidade"]
        + prazo_reserva_pts * PESOS["prazo_reserva"]
        + rating_agencia_pts * PESOS["rating_agencia"]
    )

    confidence_score = 1.0
    is_taxa_estimada = oferta.get("is_taxa_estimada", False)
    is_spread_estimado = oferta.get("is_spread_estimado", False)

    if not oferta.get("codigo"):
        confidence_score -= 0.2
    if not taxa_observada:
        confidence_score -= 0.45
    if is_taxa_estimada or is_spread_estimado:
        confidence_score -= 0.3
    if not oferta.get("vencimento"):
        confidence_score -= 0.3
    if not rating_str:
        confidence_score -= 0.10
    if not oferta.get("coordenador"):
        confidence_score -= 0.05
    if dados_operacionais_pts >= 70:
        confidence_score += 0.08
    elif dados_operacionais_pts >= 40:
        confidence_score += 0.04
    if dados_derivados_pts > 0:
        confidence_score += min(0.06, dados_derivados_pts / 1000)
        if not taxa_observada:
            confidence_score -= 0.05
    if erro_count > 0:
        confidence_score -= 0.1 * min(erro_count, 5)
    confidence_score = min(1.0, max(0.0, confidence_score))

    # Penalizacoes severas no score total
    if not taxa_observada or is_taxa_estimada:
        score_total = min(score_total, 25.0)
    if not oferta.get("vencimento"):
        score_total = min(score_total, 35.0)
    if confidence_score < 0.4:
        score_total = min(score_total, 40.0)

    decomposicao = {
        "premio_curva": round(premio_curva * PESOS["premio_curva"], 1),
        "rating": round(rating_pts * PESOS["rating"], 1),
        "garantia": round(garantia_pts * PESOS["garantia"], 1),
        "liquidez": round(liquidez_pts * PESOS["liquidez"], 1),
        "volume": round(volume_pts * PESOS["volume"], 1),
        "lastro": round(lastro_pts * PESOS["lastro"], 1),
        "issuer_presenca": round(issuer_presenca_pts * PESOS["issuer_presenca"], 1),
        "duration": round(duration_pts * PESOS["duration"], 1),
        "timing": round(timing_pts * PESOS["timing"], 1),
        "origem": round(origem_pts * PESOS["origem"], 1),
        "complexidade": round(complexidade_pts * PESOS["complexidade"], 1),
        "dados_operacionais": round(dados_operacionais_pts, 1),
        "dados_derivados": round(dados_derivados_pts, 1),
        "prazo_reserva": round(prazo_reserva_pts * PESOS["prazo_reserva"], 1),
        "rating_agencia": round(rating_agencia_pts * PESOS["rating_agencia"], 1),
    }
    qualidade_dados = "alta"
    if confidence_score < 0.55:
        qualidade_dados = "baixa"
    elif confidence_score < 0.8:
        qualidade_dados = "media"

    return {
        "score_total": round(score_total, 1),
        "score_confianca": round(confidence_score, 2),
        "qualidade_dados": qualidade_dados,
        "decomposicao": decomposicao,
        "componentes": {
            "premio_curva": premio_curva,
            "rating_pts": rating_pts,
            "garantia_pts": garantia_pts,
            "liquidez_pts": liquidez_pts,
            "volume_pts": volume_pts,
            "lastro_pts": lastro_pts,
            "issuer_presenca_pts": issuer_presenca_pts,
            "duration_pts": duration_pts,
            "timing_pts": timing_pts,
            "origem_pts": origem_pts,
            "complexidade_pts": complexidade_pts,
            "prazo_reserva_pts": prazo_reserva_pts,
            "rating_agencia_pts": rating_agencia_pts,
        },
        "spread_bps": spread,
        "rating": rating_str,
        "taxa_observada": taxa_observada,
        "derivados_usados": sorted(_derivados_meta(oferta).keys()),
    }
