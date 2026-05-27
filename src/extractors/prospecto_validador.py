from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional

logger = logging.getLogger(__name__)

INDEXADORES_VALIDOS = {"CDI", "IPCA+", "PREFIXADO", "DI", "%CDI", "IPCA", "IGPM", "IGP-M"}

PRAZO_MIN_MESES = 6
PRAZO_MAX_MESES = 360

SPREAD_MIN = -2
SPREAD_MAX = 15


def _validar_taxa(valor: Optional[float]) -> List[str]:
    falhas = []
    if valor is None:
        return []
    if valor < SPREAD_MIN or valor > SPREAD_MAX:
        falhas.append(f"taxa_fora_range: {valor} (esperado {SPREAD_MIN} a {SPREAD_MAX})")
    return falhas


def _validar_indexador(valor: Optional[str]) -> List[str]:
    falhas = []
    if valor is None:
        return []
    v = valor.upper().strip()
    if v not in INDEXADORES_VALIDOS:
        falhas.append(f"indexador_invalido: {valor}")
    return falhas


def _validar_prazo(valor: Optional[int]) -> List[str]:
    falhas = []
    if valor is None:
        return []
    if valor < PRAZO_MIN_MESES or valor > PRAZO_MAX_MESES:
        falhas.append(f"prazo_fora_range: {valor} meses (esperado {PRAZO_MIN_MESES}-{PRAZO_MAX_MESES})")
    return falhas


def _validar_coerencia(indexador: Optional[str], taxa: Optional[float]) -> List[str]:
    falhas = []
    if indexador is None or taxa is None:
        return []
    idx = indexador.upper().strip()
    if idx in ("CDI", "%CDI", "DI") and taxa < 80:
        falhas.append(f"coerencia: CDI=% com valor {taxa}% parece spread, nao percentual CDI")
    if idx == "IPCA+" and taxa > 15:
        falhas.append(f"coerencia: IPCA+ com {taxa}% parece alto para spread real")
    return falhas


def validar_extracao(
    extracao: Dict[str, Any],
    tipo_oferta: str = "rf",
) -> Dict[str, Any]:
    falhas: List[str] = []

    if tipo_oferta.lower() in ("fii", "fiagro"):
        falhas.extend(_validar_taxa(extracao.get("volume")))
        falhas.extend(_validar_prazo(extracao.get("qtde_cotas")))
    else:
        taxa = extracao.get("taxa")
        indexador = extracao.get("indexador")
        prazo = extracao.get("prazo_meses")

        falhas.extend(_validar_taxa(taxa))
        falhas.extend(_validar_indexador(indexador))
        falhas.extend(_validar_prazo(prazo))
        falhas.extend(_validar_coerencia(indexador, taxa))

    if len(falhas) == 0:
        status: Literal["OK", "DESCARTADA", "QUARENTENA"] = "OK"
        taxa_estimada = False
    elif len(falhas) == 1:
        status = "DESCARTADA"
        taxa_estimada = True
        logger.debug(f"Extração descartada (1 falha): {falhas}")
    else:
        status = "QUARENTENA"
        taxa_estimada = True
        logger.warning(f"Extração em quarentena ({len(falhas)} falhas): {falhas}")

    return {
        "status": status,
        "falhas": falhas,
        "taxa_estimada": taxa_estimada,
        "n_falhas": len(falhas),
    }
