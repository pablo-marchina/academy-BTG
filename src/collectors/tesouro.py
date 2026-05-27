from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)

TESOURO_URL = "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-4847-4c8e-86a4-c7c0b2c0f1e5/resource/8c9cb6f8-5cd2-4ae4-9cf0-57a83ed3ddd5/download/precotaxatesourodireto.csv"


def coletar_curva_tesouro() -> Optional[List[Dict[str, Any]]]:
    try:
        resp = requests.get(TESOURO_URL, timeout=30)
        resp.raise_for_status()

        from io import StringIO
        df = pd.read_csv(
            StringIO(resp.text),
            sep=";",
            decimal=",",
            encoding="latin1",
        )

        col_map = {
            "Titulo Publico": "titulo",
            "Data Vencimento": "vencimento",
            "Taxa Compra Manha": "taxa_compra",
            "Taxa Venda Manha": "taxa_venda",
            "PU Compra Manha": "pu_compra",
            "PU Venda Manha": "pu_venda",
        }
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

        curvas = []
        for _, row in df.iterrows():
            titulo = str(row.get("titulo", ""))
            if not titulo:
                continue
            curvas.append({
                "titulo": titulo,
                "vencimento": str(row.get("vencimento", "")),
                "taxa_compra": _parse_float(row.get("taxa_compra")),
                "taxa_venda": _parse_float(row.get("taxa_venda")),
                "pu_compra": _parse_float(row.get("pu_compra")),
                "pu_venda": _parse_float(row.get("pu_venda")),
                "data_coleta": datetime.now().isoformat(),
            })

        return curvas
    except Exception as e:
        logger.error(f"Erro ao coletar curva do Tesouro: {e}")
        return None


def _parse_float(valor) -> Optional[float]:
    if valor is None:
        return None
    try:
        return float(str(valor).replace("%", "").replace(",", "."))
    except (TypeError, ValueError):
        return None


def obter_taxa_soberana(prazo_anos: int = 5) -> Optional[float]:
    curvas = coletar_curva_tesouro()
    if not curvas:
        return None
    ntnbs = [c for c in curvas if "NTN-B" in c.get("titulo", "").upper()]
    if not ntnbs:
        return None
    taxa = ntnbs[0].get("taxa_venda")
    return taxa
