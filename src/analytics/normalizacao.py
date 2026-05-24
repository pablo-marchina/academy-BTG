from __future__ import annotations

import logging
import re
from datetime import date, datetime
from typing import Any, Dict, Optional

from .produto_map import normalizar_produto, LIQUIDEZ_POR_PRODUTO

logger = logging.getLogger(__name__)

TABELA_IR = [
    (180, 22.5),
    (360, 20.0),
    (720, 17.5),
    (float("inf"), 15.0),
]

PRODUTOS_ISENTOS = {"lci", "lca", "cra", "cri"}


def _parse_taxa(texto: str) -> Dict[str, Optional[float]]:
    # Extracts spread (+X%) or multiplier (X% CDI)
    # Returns {"valor": X, "is_multiplier": True/False}
    texto = texto.upper().strip()
    # Case 1: X% CDI or X % do CDI
    if re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:DO\s*)?CDI", texto):
        match = re.search(r"(\d+(?:[.,]\d+)?)", texto)
        valor = float(match.group(1).replace(".", "").replace(",", ".")) if "," in match.group(1) else float(match.group(1))
        return {"valor": valor, "is_multiplier": True}

    # Case 2: + Spread (CDI + 1.5%, IPCA + 6%)
    if "+" in texto:
        parts = texto.rsplit("+", 1)
        match = re.search(r"(\d+(?:[.,]\d+)?)", parts[-1])
        if match:
            v = match.group(1)
            valor = float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
            return {"valor": valor, "is_multiplier": False}

    # Case 3: Prefixado (just a number)
    match = re.search(r"(\d+(?:[.,]\d+)?)", texto)
    if match:
        v = match.group(1)
        valor = float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
        return {"valor": valor, "is_multiplier": False}

    return {"valor": None, "is_multiplier": False}


def normalizar_taxa(taxa_raw: str, indexador: str) -> Dict[str, Optional[float]]:
    if not taxa_raw:
        return {"taxa_cdi": None, "taxa_ipca": None, "taxa_pre": None, "percentual_cdi": None}

    taxa_raw = str(taxa_raw).strip()
    indexador = (indexador or "").upper().strip()
    texto_upper = f"{taxa_raw} {indexador}".upper()

    parsed = _parse_taxa(taxa_raw)
    valor = parsed["valor"]

    resultado = {"taxa_cdi": None, "taxa_ipca": None, "taxa_pre": None, "percentual_cdi": None}

    if valor is None:
        return resultado

    if parsed["is_multiplier"]:
        resultado["percentual_cdi"] = valor
    elif "CDI" in texto_upper:
        resultado["taxa_cdi"] = valor
    elif "IPCA" in texto_upper or "NTN-B" in texto_upper or "NTNB" in texto_upper:
        resultado["taxa_ipca"] = valor
    elif "SELIC" in texto_upper:
        resultado["taxa_cdi"] = valor * 0.935
    elif "IGPM" in texto_upper or "IGP-M" in texto_upper:
        resultado["taxa_pre"] = valor
    elif any(p in texto_upper for p in ["PRE", "PREFIXADO"]):
        resultado["taxa_pre"] = valor
    else:
        resultado["taxa_cdi"] = valor

    return resultado


def gross_up_ir(taxa: float, produto: str, prazo_dias: int = 365) -> Dict[str, float]:
    if (produto or "").lower() in PRODUTOS_ISENTOS:
        return {"taxa_bruta": taxa, "taxa_liquida": taxa, "aliquota_ir": 0.0}

    aliquota = 15.0
    for limite, alq in TABELA_IR:
        if prazo_dias <= limite:
            aliquota = alq
            break

    taxa_liquida = taxa * (1 - aliquota / 100)
    return {
        "taxa_bruta": round(taxa, 4),
        "taxa_liquida": round(taxa_liquida, 4),
        "aliquota_ir": aliquota,
    }


def _curva_por_prazo(curva: Dict[Any, Any], prazo_meses: int) -> Optional[float]:
    for chave in (prazo_meses, str(prazo_meses)):
        if chave in curva:
            try:
                return float(curva[chave])
            except (TypeError, ValueError):
                return None
    return None


def spread_vs_curva(
    taxa: float,
    indexador: str,
    prazo_meses: int,
    curvas: Dict[str, Any],
) -> Dict[str, Optional[float]]:
    indexador = (indexador or "").upper().strip()
    spread = None
    taxa_curva = None

    if "CDI" in indexador and "di_pre" in curvas:
        curva = curvas["di_pre"]
        if isinstance(curva, dict):
            taxa_curva = _curva_por_prazo(curva, prazo_meses)
    elif ("IPCA" in indexador or "NTN-B" in indexador or "NTNB" in indexador) and "ntnb" in curvas:
        curva = curvas["ntnb"]
        if isinstance(curva, dict):
            taxa_curva = _curva_por_prazo(curva, prazo_meses)

    if taxa_curva is not None and taxa_curva != 0:
        spread = round((taxa - taxa_curva) * 100, 2)

    return {
        "spread_bps": spread,
        "taxa_curva": round(taxa_curva, 4) if taxa_curva is not None else None,
    }


def _prazo_dias(vencimento: Any) -> int:
    if not vencimento or len(str(vencimento)) < 10:
        return 365
    try:
        if isinstance(vencimento, date):
            return max((vencimento - date.today()).days, 1)
        dv = datetime.strptime(str(vencimento)[:10], "%Y-%m-%d")
        return max((dv.date() - date.today()).days, 1)
    except ValueError:
        return 365


def normalizar_oferta(
    oferta: Dict[str, Any],
    curvas: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    indexador = oferta.get("indexador", "")
    taxa_raw = oferta.get("taxa_raw", "")
    produto = oferta.get("produto", "")

    taxas = normalizar_taxa(taxa_raw, indexador)
    taxa = taxas.get("taxa_cdi") or taxas.get("taxa_ipca") or taxas.get("taxa_pre") or 0.0
    prazo_dias = _prazo_dias(oferta.get("vencimento", ""))
    ir = gross_up_ir(taxa, produto, prazo_dias)

    resultado = {
        **taxas,
        **ir,
        "prazo_dias": prazo_dias,
        "prazo_meses": max(prazo_dias // 30, 1),
        "prazo_anos": round(prazo_dias / 365, 1),
        "taxa_observada": taxa > 0,
        "spread_bps": None,
        "taxa_curva": None,
        "produto_normalizado": normalizar_produto(oferta.get("produto", "")),
    }

    if curvas and taxa > 0:
        resultado.update(spread_vs_curva(taxa, indexador, resultado["prazo_meses"], curvas))

    return resultado
