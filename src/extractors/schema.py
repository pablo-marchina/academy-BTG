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
    garantia: Optional[str] = ""
    coordenador: Optional[str] = None
    volume_mm: Optional[str] = None
    isin: Optional[str] = None
    isento_ir: Optional[str] = None
    confidence_score: Optional[str] = None

    model_config = {"extra": "ignore"}


CAMPOS_NUMERICOS = {"spread_bps", "prazo_meses", "volume_mm", "confidence_score"}
CAMPOS_EXATOS = {"isin", "produto", "indexador", "isento_ir"}
CAMPOS_SEMANTICOS = {"emissor", "coordenador", "garantia", "taxa_raw", "rating", "vencimento"}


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
