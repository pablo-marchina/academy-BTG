from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from ..config import settings

logger = logging.getLogger(__name__)

scheduler: BackgroundScheduler | None = None


def _calendario_b3_dia_util() -> bool:
    try:
        from .calendar_br import is_business_day
        return is_business_day()
    except Exception:
        return True


def _executar_coleta():
    if not _calendario_b3_dia_util():
        logger.info("[Scheduler] Dia nao util - pulando coleta")
        return
    try:
        from ..agents.gestor import run_pipeline
        logger.info("[Scheduler] Iniciando coleta automatica...")
        resultado = asyncio.run(run_pipeline())
        logger.info(f"[Scheduler] Coleta concluida: {resultado.get('status', 'ok')}")
    except Exception as e:
        logger.error(f"[Scheduler] Erro na coleta automatica: {e}")
    try:
        from ..analytics.alertas import gerar_alertas
        alertas = gerar_alertas()
        logger.info("[Scheduler] %d alertas competitivos gerados", len(alertas))
    except Exception as e:
        logger.error("[Scheduler] Erro ao gerar alertas: %s", e)


def _executar_backfill():
    try:
        from scripts.backfill_complementos import backfill_complementos
        logger.info("[Scheduler] Iniciando backfill de complementos...")
        backfill_complementos()
        logger.info("[Scheduler] Backfill concluido")
    except Exception as e:
        logger.error(f"[Scheduler] Erro no backfill: {e}")


def iniciar_scheduler() -> BackgroundScheduler:
    global scheduler
    if scheduler and scheduler.running:
        logger.info("[Scheduler] Ja em execucao")
        return scheduler

    scheduler = BackgroundScheduler(timezone="America/Sao_Paulo")

    scheduler.add_job(
        func=_executar_coleta,
        trigger=CronTrigger(hour=20, minute=30, timezone="America/Sao_Paulo"),
        id="coleta_diaria",
        name="Coleta diaria de ofertas (20:30 BRT)",
        replace_existing=True,
    )

    scheduler.add_job(
        func=_executar_coleta,
        trigger=IntervalTrigger(hours=6),
        id="coleta_periodica",
        name="Coleta periodica a cada 6h",
        replace_existing=True,
    )

    scheduler.add_job(
        func=_executar_backfill,
        trigger=CronTrigger(hour=3, minute=0, timezone="America/Sao_Paulo"),
        id="backfill_diario",
        name="Backfill de complementos (03:00 BRT)",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("[Scheduler] Iniciado com sucesso")
    return scheduler


def parar_scheduler():
    global scheduler
    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("[Scheduler] Parado")
        scheduler = None


def status_scheduler() -> dict:
    global scheduler
    if scheduler and scheduler.running:
        jobs = [
            {
                "id": job.id,
                "name": job.name,
                "next_run": str(job.next_run_time) if job.next_run_time else None,
            }
            for job in scheduler.get_jobs()
        ]
        return {"status": "running", "jobs": jobs}
    return {"status": "stopped", "jobs": []}
