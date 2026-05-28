from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)

TESOURO_DATASET_ID = "df56aa42-4847-4c8e-86a4-c7c0b2c0f1e5"
TESOURO_CKAN_PACKAGE_URL = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show"
TESOURO_URL_FALLBACK = "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-4847-4c8e-86a4-c7c0b2c0f1e5/resource/8c9cb6f8-5cd2-4ae4-9cf0-57a83ed3ddd5/download/precotaxatesourodireto.csv"


def _descobrir_url_precos() -> str:
    try:
        resp = requests.get(TESOURO_CKAN_PACKAGE_URL, params={"id": TESOURO_DATASET_ID}, timeout=15)
        if resp.status_code != 200:
            return TESOURO_URL_FALLBACK
        payload = resp.json()
        recursos = payload.get("result", {}).get("resources", []) if payload.get("success") else []
        candidatos = [
            recurso
            for recurso in recursos
            if recurso.get("url")
            and "csv" in str(recurso.get("format", "")).lower()
            and (
                "preco" in str(recurso.get("name", "")).lower()
                or "taxa" in str(recurso.get("name", "")).lower()
                or "preco" in str(recurso.get("url", "")).lower()
                or "taxa" in str(recurso.get("url", "")).lower()
            )
        ]
        candidatos.sort(key=lambda r: r.get("last_modified") or r.get("created") or "", reverse=True)
        return candidatos[0]["url"] if candidatos else TESOURO_URL_FALLBACK
    except Exception as e:
        logger.debug("[Tesouro] Falha na descoberta CKAN: %s", e)
        return TESOURO_URL_FALLBACK


def coletar_curva_tesouro() -> list[dict[str, Any]]:
    try:
        url = _descobrir_url_precos()
        resp = requests.get(url, timeout=30)
        if resp.status_code == 404 and url != TESOURO_URL_FALLBACK:
            resp = requests.get(TESOURO_URL_FALLBACK, timeout=30)
        if resp.status_code == 404:
            logger.info("[Tesouro] Recurso de precos/taxas indisponivel (404); seguindo sem curva")
            return []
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
        logger.warning("Erro ao coletar curva do Tesouro: %s", e)
        return []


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
