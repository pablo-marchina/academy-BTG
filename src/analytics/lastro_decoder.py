from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

LASTRO_PESOS = {
    "recebiveis_imobiliarios": 100,
    "creditos_imobiliarios": 100,
    "imovel": 90,
    "titulos_publicos": 80,
    "debentures": 70,
    "cotas_de_fii": 60,
    "acoes": 40,
    "nao_especificado": 20,
}


def decodificar_lastro(oferta: Dict[str, Any]) -> Dict[str, Any]:
    produto = (oferta.get("produto", "") or "").lower()
    garantia = (oferta.get("garantias") or oferta.get("garantia") or "").lower()
    destinacao = (oferta.get("destinacao_recursos") or "").lower()
    setor = (oferta.get("setor") or oferta.get("segmento_fii") or "").lower()

    tipo_lastro = "nao_especificado"
    score = 20
    descricao = "Lastro não especificado"

    if produto == "cri":
        tipo_lastro = "recebiveis_imobiliarios"
        score = 100
        descricao = "Certificado de Recebíveis Imobiliários — lastro em créditos imobiliários"
    elif produto == "cra":
        tipo_lastro = "recebiveis_do_agronegocio"
        score = 100
        descricao = "Certificado de Recebíveis do Agronegócio — lastro em créditos do agronegócio"
    elif produto == "debenture":
        if "incentivada" in produto or "lei 12.431" in destinacao:
            tipo_lastro = "debentures_incentivadas"
            score = 80
            descricao = "Debênture Incentivada (Lei 12.431) — lastro em projetos de infraestrutura"
        else:
            tipo_lastro = "debentures"
            score = 70
            descricao = "Debênture — lastro genérico corporativo"
    elif produto == "fii" or setor:
        tipo_lastro = "cotas_de_fii"
        score = 60
        descricao = f"Cotas de Fundo Imobiliário — segmento {setor or 'não especificado'}"
    elif produto == "lci":
        tipo_lastro = "creditos_imobiliarios"
        score = 100
        descricao = "Letra de Crédito Imobiliário — lastro em créditos imobiliários"
    elif produto == "lca":
        tipo_lastro = "creditos_do_agronegocio"
        score = 100
        descricao = "Letra de Crédito do Agronegócio — lastro em créditos do agronegócio"
    elif produto == "fidc":
        tipo_lastro = "direitos_creditorios"
        score = 50
        descricao = "Fundo de Investimento em Direitos Creditórios"

    if "real" in garantia:
        score = min(score + 10, 100)
        descricao += " com garantia real"
    elif "fidejussoria" in garantia:
        descricao += " com garantia fidejussória"

    return {
        "tipo_lastro": tipo_lastro,
        "score_qualidade": score,
        "descricao": descricao,
        "garantia": garantia,
        "produto": produto,
    }
