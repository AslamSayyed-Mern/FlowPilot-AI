from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schedule import ScheduledJob
from app.models.workflow import Workflow, WorkflowVersion
from app.workflow.engine import start_execution
from app.workflow.schema import WorkflowDefinition
from app.workflow.validator import validate_workflow


def compute_next_run(kind: str, from_dt: datetime | None = None) -> datetime:
    base = from_dt or datetime.now(UTC)
    if kind == "hourly":
        return base + timedelta(hours=1)
    if kind == "weekly":
        return base + timedelta(days=7)
    return base + timedelta(days=1)


async def activate_workflow(db: AsyncSession, workflow_id: UUID, owner_id: UUID) -> Workflow:
    wf = await db.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == owner_id))
    if not wf or not wf.current_version_id:
        raise ValueError("Workflow not found.")
    ver = await db.scalar(select(WorkflowVersion).where(WorkflowVersion.id == wf.current_version_id))
    definition = WorkflowDefinition.model_validate(ver.definition)
    val = validate_workflow(definition)
    if not val.valid:
        raise ValueError(val.errors[0].message)

    wf.status = "active"
    if definition.trigger.type == "trigger.schedule":
        kind = definition.trigger.schedule_kind or "daily"
        job = await db.scalar(select(ScheduledJob).where(ScheduledJob.workflow_id == wf.id))
        if not job:
            job = ScheduledJob(
                workflow_id=wf.id,
                owner_id=owner_id,
                kind=kind,
                cron_expr=definition.trigger.cron_expr,
                timezone=definition.trigger.timezone or "UTC",
                next_run_at=compute_next_run(kind),
                enabled=True,
            )
            db.add(job)
        else:
            job.enabled = True
            job.kind = kind
            job.next_run_at = compute_next_run(kind)

    await db.commit()
    await db.refresh(wf)
    return wf


async def deactivate_workflow(db: AsyncSession, workflow_id: UUID, owner_id: UUID) -> Workflow:
    wf = await db.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == owner_id))
    if not wf:
        raise ValueError("Workflow not found.")
    wf.status = "inactive"
    job = await db.scalar(select(ScheduledJob).where(ScheduledJob.workflow_id == wf.id))
    if job:
        job.enabled = False
    await db.commit()
    await db.refresh(wf)
    return wf


async def run_due_scheduled_jobs(db: AsyncSession, *, now: datetime | None = None) -> int:
    current = now or datetime.now(UTC)
    jobs = (
        await db.scalars(
            select(ScheduledJob).where(ScheduledJob.enabled.is_(True), ScheduledJob.next_run_at <= current)
        )
    ).all()
    count = 0
    for job in jobs:
        await start_execution(
            db,
            job.workflow_id,
            job.owner_id,
            trigger_type="schedule",
            trigger_payload={"scheduled_at": current.isoformat()},
        )
        job.last_run_at = current
        job.next_run_at = compute_next_run(job.kind, current)
        count += 1
    await db.commit()
    return count
