from __future__ import annotations

from datetime import date, datetime
from typing import Any


STATUS_VALIDOS = {"nova", "em_reserva", "encerrada", "liquidada", "sem_cronograma"}


def inferir_status_ciclo(oferta: dict[str, Any], hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    meta = oferta.get("metadata") or oferta.get("metadata_json") or {}
    if not isinstance(meta, dict):
        meta = {}

    status = str(oferta.get("status_ciclo") or meta.get("status_ciclo") or meta.get("status") or "").lower().strip()
    if status in STATUS_VALIDOS:
        return status

    fim_reserva = _parse_data(_first(oferta, meta, "data_fim_reserva", "fim_reserva", "encerramento_reserva"))
    inicio_reserva = _parse_data(_first(oferta, meta, "data_inicio_reserva", "inicio_reserva"))
    liquidacao = _parse_data(_first(oferta, meta, "data_liquidacao", "liquidacao"))
    prazo_reserva_dias = _parse_int(_first(oferta, meta, "prazo_reserva_dias"))

    if liquidacao and liquidacao < hoje:
        return "liquidada"
    if fim_reserva and fim_reserva < hoje:
        return "encerrada"
    if inicio_reserva and inicio_reserva <= hoje and (fim_reserva is None or fim_reserva >= hoje):
        return "em_reserva"
    if prazo_reserva_dias and prazo_reserva_dias > 0:
        return "em_reserva"
    if inicio_reserva and inicio_reserva > hoje:
        return "nova"
    return "sem_cronograma"


def _first(oferta: dict, meta: dict, *keys: str):
    for key in keys:
        if oferta.get(key) not in (None, ""):
            return oferta.get(key)
        if meta.get(key) not in (None, ""):
            return meta.get(key)
    return None


def _parse_data(valor) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if not valor:
        return None
    texto = str(valor).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto[:10], fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(texto).date()
    except ValueError:
        return None


def _parse_int(valor) -> int | None:
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None
