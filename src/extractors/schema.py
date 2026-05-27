from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


def _parsear_volume(v) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return round(float(s), 2)
    except (ValueError, TypeError):
        return None


class ProspectoEssencial(BaseModel):
    emissor: Optional[str] = ""
    produto: Optional[str] = ""
    indexador: Optional[str] = ""
    taxa_raw: Optional[str] = ""
    spread_bps: Optional[str] = None
    vencimento: Optional[str] = None
    prazo_meses: Optional[str] = None
    rating: Optional[str] = None
    rating_agencia: Optional[str] = None
    garantia: Optional[str] = ""
    lastro: Optional[str] = ""
    coordenador: Optional[str] = None
    ticker: Optional[str] = None
    volume_mm: Optional[str] = None
    isin: Optional[str] = None
    publico_alvo: Optional[str] = None
    cronograma: Optional[str] = None
    inicio_reserva: Optional[str] = None
    fim_reserva: Optional[str] = None
    liquidacao: Optional[str] = None
    preco_oferta: Optional[str] = None
    valor_total: Optional[str] = None
    valor_nominal: Optional[str] = None
    quantidade_total: Optional[str] = None
    patrimonio_liquido: Optional[str] = None
    numero_cotas: Optional[str] = None
    valor_patrimonial_por_cota: Optional[str] = None
    administrador: Optional[str] = None
    gestor: Optional[str] = None
    custodiante: Optional[str] = None
    escriturador: Optional[str] = None
    destinacao_recursos: Optional[str] = None
    subordinacao: Optional[str] = None
    isento_ir: Optional[str] = None
    confidence_score: Optional[str] = None

    model_config = {"extra": "ignore"}


CAMPOS_NUMERICOS = {
    "spread_bps",
    "prazo_meses",
    "volume_mm",
    "preco_oferta",
    "valor_total",
    "valor_nominal",
    "quantidade_total",
    "patrimonio_liquido",
    "numero_cotas",
    "valor_patrimonial_por_cota",
    "confidence_score",
}
CAMPOS_EXATOS = {"isin", "produto", "indexador", "isento_ir", "ticker"}
CAMPOS_SEMANTICOS = {
    "emissor",
    "coordenador",
    "garantia",
    "taxa_raw",
    "rating",
    "rating_agencia",
    "lastro",
    "vencimento",
    "publico_alvo",
    "cronograma",
    "administrador",
    "gestor",
    "custodiante",
    "escriturador",
    "inicio_reserva",
    "fim_reserva",
    "liquidacao",
    "destinacao_recursos",
    "subordinacao",
}


def validar_campo(nome: str, valor) -> tuple[bool, str]:
    if valor is None or valor == "" or valor == 0.0:
        return False, "vazio"
    if nome in CAMPOS_NUMERICOS:
        try:
            float(valor)
            return True, "ok"
        except (TypeError, ValueError):
            return False, "nao numerico"
    if nome in CAMPOS_EXATOS:
        if isinstance(valor, str) and len(valor) > 0:
            return True, "ok"
        return False, "invalido"
    if nome in CAMPOS_SEMANTICOS:
        if isinstance(valor, str) and len(valor) >= 2:
            return True, "ok"
        return False, "curto demais"
    return True, "ok"


def avaliar_completeza(extraido: dict) -> float:
    essenciais = ["emissor", "produto", "indexador", "taxa_raw"]
    importantes = ["vencimento", "rating", "coordenador", "garantia", "volume_mm"]
    ok = sum(1 for c in essenciais if extraido.get(c))
    ok += 0.5 * sum(1 for c in importantes if extraido.get(c))
    total = len(essenciais) + 0.5 * len(importantes)
    return min(ok / total, 1.0)
