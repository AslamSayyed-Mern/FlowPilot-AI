import asyncio
from uuid import UUID

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "flowpilot",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.timezone = "UTC"
celery_app.conf.beat_schedule = {
    "flowpilot-scheduler-tick": {
        "task": "app.workers.celery_app.scheduler_tick_task",
        "schedule": 60.0,
    }
}


@celery_app.task(name="app.workers.celery_app.run_workflow_task")
def run_workflow_task(workflow_id: str, owner_id: str, trigger_type: str = "schedule") -> str:
    from app.core.db import SessionLocal
    from app.workflow.engine import start_execution

    async def _run() -> str:
        async with SessionLocal() as db:
            exe = await start_execution(db, UUID(workflow_id), UUID(owner_id), trigger_type=trigger_type)
            return str(exe.id)

    return asyncio.run(_run())


@celery_app.task(name="app.workers.celery_app.scheduler_tick_task")
def scheduler_tick_task() -> int:
    from app.core.db import SessionLocal
    from app.scheduler.service import run_due_scheduled_jobs

    async def _tick() -> int:
        async with SessionLocal() as db:
            return await run_due_scheduled_jobs(db)

    return asyncio.run(_tick())
