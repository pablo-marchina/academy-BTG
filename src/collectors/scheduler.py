from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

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
        resultado = asyncio.run(run_pipeline(force=True))
        logger.info(f"[Scheduler] Coleta concluida: {resultado.get('status', 'ok')}")
    except Exception as e:
        logger.error(f"[Scheduler] Erro na coleta automatica: {e}")
    try:
        from ..analytics.alertas import gerar_alertas
        alertas = gerar_alertas()
        logger.info("[Scheduler] %d alertas competitivos gerados", len(alertas))
    except Exception as e:
        logger.error("[Scheduler] Erro ao gerar alertas: %s", e)


def _ultima_coleta() -> datetime | None:
    try:
        from ..db.engine import SessionLocal, init_db
        from ..db.models import PipelineRun

        init_db()
        session = SessionLocal()
        try:
            ultimo = session.query(PipelineRun).order_by(PipelineRun.criado_em.desc()).first()
            return ultimo.criado_em if ultimo and ultimo.criado_em else None
        finally:
            session.close()
    except Exception as e:
        logger.warning("[Scheduler] Nao foi possivel verificar ultima coleta: %s", e)
        return None


def precisa_coleta_recuperacao(agora: datetime | None = None) -> bool:
    if not settings.COLETA_STARTUP_CATCHUP:
        return False
    ultima = _ultima_coleta()
    if ultima is None:
        return True
    agora = agora or datetime.now(ultima.tzinfo)
    if ultima.tzinfo is None and agora.tzinfo is not None:
        agora = agora.replace(tzinfo=None)
    idade = agora - ultima
    return idade >= timedelta(hours=settings.COLETA_MAX_AGE_HOURS)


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
        trigger=IntervalTrigger(minutes=settings.COLETA_INTERVALO_MINUTOS),
        id="coleta_periodica",
        name=f"Coleta periodica a cada {settings.COLETA_INTERVALO_MINUTOS}min",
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
    if precisa_coleta_recuperacao():
        scheduler.add_job(
            func=_executar_coleta,
            trigger=DateTrigger(run_date=datetime.now(scheduler.timezone)),
            id="coleta_recuperacao_startup",
            name="Coleta imediata de recuperacao por dados antigos",
            replace_existing=True,
            max_instances=1,
        )
        logger.info("[Scheduler] Coleta de recuperacao agendada por dados antigos")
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
