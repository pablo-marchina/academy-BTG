from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Optional

logger = logging.getLogger(__name__)


def to_tea(
    indexador: str,
    taxa: float,
    cdi_anual: float,
    ipca_anual: float,
) -> Optional[float]:
    if not taxa or not indexador:
        return None
    idx = indexador.upper().strip()
    if idx in ("CDI", "%CDI", "DI"):
        if cdi_anual and cdi_anual > 0:
            return cdi_anual * (taxa / 100)
        return taxa
    if idx in ("IPCA+", "IPCA", "IGPM", "IGP-M"):
        if ipca_anual and ipca_anual > 0:
            return ((1 + ipca_anual / 100) * (1 + taxa / 100) - 1) * 100
        return taxa
    if idx in ("PRE", "PREFIXADO"):
        return taxa
    return taxa


def du_to_dc(dias_uteis: int) -> int:
    return int(dias_uteis * 1.4)


def interpolar_vertice_di(
    prazo_dias_corridos: int,
    curva_di: Optional[list[dict]] = None,
) -> Optional[float]:
    if not curva_di or prazo_dias_corridos <= 0:
        return None
    vertices = sorted(
        [(v.get("prazo_dias", 0), v.get("taxa", 0)) for v in curva_di if v.get("prazo_dias") and v.get("taxa")],
        key=lambda x: x[0],
    )
    if not vertices:
        return None
    if prazo_dias_corridos <= vertices[0][0]:
        return vertices[0][1]
    if prazo_dias_corridos >= vertices[-1][0]:
        return vertices[-1][1]
    for i in range(len(vertices) - 1):
        p1, t1 = vertices[i]
        p2, t2 = vertices[i + 1]
        if p1 <= prazo_dias_corridos <= p2:
            frac = (prazo_dias_corridos - p1) / (p2 - p1) if p2 != p1 else 0
            return t1 + frac * (t2 - t1)
    return None


def calcular_urgency_score(dias_ate_fechamento: Optional[float], score_oferta: Optional[float]) -> float:
    if dias_ate_fechamento is None:
        return 50.0
    dias = max(0, dias_ate_fechamento)
    if dias <= 1:
        return 100.0
    if dias <= 3:
        return 85.0
    if dias <= 7:
        return 70.0
    if dias <= 14:
        return 50.0
    if dias <= 30:
        return 30.0
    return 10.0


def calcular_premio_credito(rating: Optional[str], tabela: Optional[dict] = None) -> float:
    if not rating:
        return 50.0
    r = rating.upper().strip()
    default_table = {
        "AAA": 100, "AA+": 90, "AA": 85, "AA-": 80,
        "A+": 75, "A": 70, "A-": 65,
        "BBB+": 50, "BBB": 45, "BBB-": 40,
        "BB+": 25, "BB": 20, "BB-": 15,
        "B+": 10, "B": 5, "CCC": 0,
    }
    table = tabela or default_table
    for key in sorted(table.keys(), reverse=True):
        if r.startswith(key) or r == key:
            return table[key]
    return 30.0


def calcular_spread_vs_benchmark(
    taxa_oferta: float,
    indexador: str,
    cdi_anual: float,
    ipca_anual: float,
    taxa_benchmark: Optional[float] = None,
) -> Optional[float]:
    tea = to_tea(indexador, taxa_oferta, cdi_anual, ipca_anual)
    if tea is None:
        return None
    if taxa_benchmark is not None:
        return round(tea - taxa_benchmark, 2)
    if indexador.upper().strip() in ("CDI", "%CDI", "DI"):
        if cdi_anual:
            return round(tea - cdi_anual, 2)
    if indexador.upper().strip() in ("IPCA+", "IPCA", "IGPM", "IGP-M"):
        if ipca_anual:
            return round(tea - ((1 + ipca_anual / 100) * (1 + 0) - 1) * 100, 2)
    return None


def calcular_percentile(valor: float, distribuicao: list[float]) -> float:
    if not distribuicao:
        return 0.5
    abaixo = sum(1 for v in distribuicao if v < valor)
    return abaixo / len(distribuicao)


def normalizar_por_percentil(valor: float, distribuicao: list[float], min_score: float = 0, max_score: float = 100) -> float:
    percentile = calcular_percentile(valor, distribuicao)
    return min_score + percentile * (max_score - min_score)
