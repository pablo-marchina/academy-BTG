from __future__ import annotations

from datetime import datetime, timedelta


def test_scheduler_inicia_e_expoe_jobs(monkeypatch):
    from src.collectors import scheduler as scheduler_mod
    from src.collectors.scheduler import iniciar_scheduler, parar_scheduler, status_scheduler

    monkeypatch.setattr(scheduler_mod.settings, "COLETA_STARTUP_CATCHUP", False)

    try:
        scheduler = iniciar_scheduler()
        status = status_scheduler()

        assert scheduler.running is True
        assert status["status"] == "running"
        assert {job["id"] for job in status["jobs"]} >= {"coleta_diaria", "coleta_periodica", "backfill_diario"}
    finally:
        parar_scheduler()


def test_scheduler_detecta_dados_antigos(monkeypatch):
    from src.collectors import scheduler as scheduler_mod

    agora = datetime(2026, 5, 28, 12, 0, 0)
    monkeypatch.setattr(scheduler_mod.settings, "COLETA_STARTUP_CATCHUP", True)
    monkeypatch.setattr(scheduler_mod.settings, "COLETA_MAX_AGE_HOURS", 6)
    monkeypatch.setattr(scheduler_mod, "_ultima_coleta", lambda: agora - timedelta(hours=7))

    assert scheduler_mod.precisa_coleta_recuperacao(agora) is True


def test_scheduler_nao_recupera_dados_recentes(monkeypatch):
    from src.collectors import scheduler as scheduler_mod

    agora = datetime(2026, 5, 28, 12, 0, 0)
    monkeypatch.setattr(scheduler_mod.settings, "COLETA_STARTUP_CATCHUP", True)
    monkeypatch.setattr(scheduler_mod.settings, "COLETA_MAX_AGE_HOURS", 6)
    monkeypatch.setattr(scheduler_mod, "_ultima_coleta", lambda: agora - timedelta(hours=2))

    assert scheduler_mod.precisa_coleta_recuperacao(agora) is False
