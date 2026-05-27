from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

CACHE: Dict[str, Any] = {}
CACHE_TTL = 3600


def _get_copom_dates() -> List[str]:
    try:
        resp = requests.get(
            "https://www.bcb.gov.br/api/conteudo/app/copom/calendariocopom",
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        reunioes = data.get("conteudo", []) if isinstance(data, dict) else data
        return [
            r.get("data") or r.get("Data") or r.get("dataReuniao", "")
            for r in reunioes
        ]
    except Exception as e:
        logger.warning(f"Erro ao obter calendário COPOM: {e}")
        return []


def _get_ipca_dates() -> List[Dict[str, Any]]:
    try:
        ano = datetime.now().year
        resp = requests.get(
            f"https://servicodados.ibge.gov.br/api/v3/calendario?produto=9258&ano={ano}",
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return [
            {"data": item.get("data", ""), "indicador": "IPCA"}
            for item in (data if isinstance(data, list) else [])
        ]
    except Exception as e:
        logger.warning(f"Erro ao obter calendário IPCA: {e}")
        return []


def _get_tesouro_leiloes() -> List[Dict[str, Any]]:
    try:
        resp = requests.get(
            "https://www.tesourotransparente.gov.br/ckan/dataset/calendario-leiloes",
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        records = data if isinstance(data, list) else data.get("records", [])
        return [
            {"data": r.get("data") or r.get("Data", ""), "indicador": "Leilão Tesouro"}
            for r in records
        ]
    except Exception as e:
        logger.warning(f"Erro ao obter leilões do Tesouro: {e}")
        return []


def _get_feriados() -> List[Dict[str, Any]]:
    try:
        ano = datetime.now().year
        resp = requests.get(
            f"https://brasilapi.com.br/api/feriados/v1/{ano}",
            timeout=10,
        )
        resp.raise_for_status()
        feriados = resp.json()
        return [
            {"data": f.get("data", ""), "indicador": f"Feriado: {f.get('nome', '')}", "tipo": "feriado"}
            for f in feriados
        ]
    except Exception as e:
        logger.warning(f"Erro ao obter feriados: {e}")
        return []


def obter_calendario_macro(dias: int = 30) -> List[Dict[str, Any]]:
    cache_key = f"calendario_{dias}"
    if cache_key in CACHE:
        age = (datetime.now() - CACHE[cache_key]["ts"]).total_seconds()
        if age < CACHE_TTL:
            return CACHE[cache_key]["data"]

    eventos: List[Dict[str, Any]] = []
    hoje = date.today()
    data_limite = hoje + timedelta(days=dias)

    for data_str in _get_copom_dates():
        try:
            d = datetime.strptime(data_str[:10], "%Y-%m-%d").date()
            if hoje <= d <= data_limite:
                eventos.append({"data": d.isoformat(), "indicador": "COPOM", "tipo": "macro"})
        except (ValueError, TypeError):
            pass

    for e in _get_ipca_dates():
        try:
            d = datetime.strptime(e["data"][:10], "%Y-%m-%d").date()
            if hoje <= d <= data_limite:
                eventos.append({"data": d.isoformat(), "indicador": "IPCA", "tipo": "macro"})
        except (ValueError, TypeError):
            pass

    for e in _get_tesouro_leiloes():
        try:
            d = datetime.strptime(e["data"][:10], "%Y-%m-%d").date()
            if hoje <= d <= data_limite:
                eventos.append({"data": d.isoformat(), "indicador": e["indicador"], "tipo": "tesouro"})
        except (ValueError, TypeError):
            pass

    for f in _get_feriados():
        try:
            d = datetime.strptime(f["data"][:10], "%Y-%m-%d").date()
            if hoje <= d <= data_limite:
                eventos.append({"data": d.isoformat(), "indicador": f["indicador"], "tipo": "feriado"})
        except (ValueError, TypeError):
            pass

    eventos.sort(key=lambda x: x["data"])
    CACHE[cache_key] = {"data": eventos, "ts": datetime.now()}
    return eventos
