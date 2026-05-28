from __future__ import annotations

from datetime import date, timedelta

FERIADOS_B3_2026 = {
    date(2026, 1, 1): "Confraternizacao Universal",
    date(2026, 2, 16): "Carnaval",
    date(2026, 2, 17): "Carnaval",
    date(2026, 4, 3): "Sexta-Feira Santa",
    date(2026, 4, 21): "Tiradentes",
    date(2026, 5, 1): "Dia do Trabalho",
    date(2026, 6, 4): "Corpus Christi",
    date(2026, 9, 7): "Independencia",
    date(2026, 10, 12): "Nossa Senhora Aparecida",
    date(2026, 11, 2): "Finados",
    date(2026, 11, 20): "Consciencia Negra",
    date(2026, 12, 24): "Vespera de Natal",
    date(2026, 12, 25): "Natal",
    date(2026, 12, 31): "Vespera de Ano Novo",
}

HORARIO_ESPECIAL = {
    date(2026, 2, 18): "Carnaval - horario especial (abertura 12h45)",
}


def eh_dia_util(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    if d in FERIADOS_B3_2026:
        return False
    return True


def proximo_dia_util(d: date) -> date:
    d = d + timedelta(days=1)
    while not eh_dia_util(d):
        d = d + timedelta(days=1)
    return d


def is_business_day(d: date | None = None) -> bool:
    return eh_dia_util(d or date.today())


def obter_feriados_b3() -> list[str]:
    return sorted(d.isoformat() for d in FERIADOS_B3_2026)
