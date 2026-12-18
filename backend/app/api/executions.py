import asyncio
import json
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.approval import Approval
from app.models.execution import Execution, ExecutionStep
from app.models.user import User
from app.models.workflow import Workflow
from app.scheduler.service import activate_workflow, deactivate_workflow
from app.workflow.engine import retry_execution, start_execution

router = APIRouter(tags=["executions"])


class RunRequest(BaseModel):
    payload: dict[str, Any] | None = None
    idempotency_key: str | None = None


def _serialize_execution(exe: Execution, steps: list[ExecutionStep] | None = None) -> dict[str, Any]:
    data = {
        "id": str(exe.id),
        "workflow_id": str(exe.workflow_id),
        "workflow_version_id": str(exe.workflow_version_id),
        "status": exe.status,
        "trigger_type": exe.trigger_type,
        "trigger_payload": exe.trigger_payload,
        "current_node_id": exe.current_node_id,
        "error_summary": exe.error_summary,
        "started_at": exe.started_at.isoformat() if exe.started_at else None,
        "completed_at": exe.completed_at.isoformat() if exe.completed_at else None,
        "duration_ms": exe.duration_ms,
        "created_at": exe.created_at.isoformat(),
    }
    if steps is not None:
        data["steps"] = [
            {
                "id": str(s.id),
                "node_id": s.node_id,
                "node_type": s.node_type,
                "status": s.status,
                "attempt": s.attempt,
                "input_redacted": s.input_redacted,
                "output_redacted": s.output_redacted,
                "error_message": s.error_message,
                "retry_count": s.retry_count,
                "side_effect_committed": s.side_effect_committed,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            }
            for s in steps
        ]
    return data


@router.get("/api/dashboard/stats")
async def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    total_wf = await db.scalar(
        select(func.count()).select_from(Workflow).where(Workflow.owner_id == current_user.id, Workflow.is_template.is_(False))
    ) or 0
    active_wf = await db.scalar(
        select(func.count()).select_from(Workflow).where(
            Workflow.owner_id == current_user.id, Workflow.is_template.is_(False), Workflow.status == "active"
        )
    ) or 0
    success_runs = await db.scalar(
        select(func.count()).select_from(Execution).where(Execution.owner_id == current_user.id, Execution.status == "completed")
    ) or 0
    failed_runs = await db.scalar(
        select(func.count()).select_from(Execution).where(Execution.owner_id == current_user.id, Execution.status == "failed")
    ) or 0
    pending_approvals = await db.scalar(
        select(func.count()).select_from(Approval).where(Approval.owner_id == current_user.id, Approval.status == "pending")
    ) or 0
    return {
        "total_workflows": int(total_wf),
        "active_workflows": int(active_wf),
        "successful_executions": int(success_runs),
        "failed_executions": int(failed_runs),
        "pending_approvals": int(pending_approvals),
    }


@router.post("/api/workflows/{workflow_id}/test")
async def test_workflow(
    workflow_id: UUID,
    body: RunRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    req = body or RunRequest()
    exe = await start_execution(
        db,
        workflow_id,
        current_user.id,
        trigger_type="test",
        trigger_payload=req.payload,
        idempotency_key=req.idempotency_key,
    )
    steps = (await db.scalars(select(ExecutionStep).where(ExecutionStep.execution_id == exe.id))).all()
    return _serialize_execution(exe, list(steps))


@router.post("/api/workflows/{workflow_id}/run")
async def run_workflow(
    workflow_id: UUID,
    body: RunRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    req = body or RunRequest()
    exe = await start_execution(
        db,
        workflow_id,
        current_user.id,
        trigger_type="manual",
        trigger_payload=req.payload,
        idempotency_key=req.idempotency_key,
    )
    steps = (await db.scalars(select(ExecutionStep).where(ExecutionStep.execution_id == exe.id))).all()
    return _serialize_execution(exe, list(steps))


@router.post("/api/workflows/{workflow_id}/activate")
async def activate_workflow_endpoint(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    try:
        wf = await activate_workflow(db, workflow_id, current_user.id)
        return {"id": str(wf.id), "status": wf.status}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/api/workflows/{workflow_id}/deactivate")
async def deactivate_workflow_endpoint(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    try:
        wf = await deactivate_workflow(db, workflow_id, current_user.id)
        return {"id": str(wf.id), "status": wf.status}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/api/executions")
async def list_executions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        await db.scalars(
            select(Execution).where(Execution.owner_id == current_user.id).order_by(Execution.created_at.desc()).limit(50)
        )
    ).all()
    return [_serialize_execution(r) for r in rows]


@router.get("/api/executions/{execution_id}")
async def get_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    exe = await db.scalar(select(Execution).where(Execution.id == execution_id, Execution.owner_id == current_user.id))
    if not exe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    steps = (
        await db.scalars(
            select(ExecutionStep).where(ExecutionStep.execution_id == exe.id).order_by(ExecutionStep.started_at.asc())
        )
    ).all()
    return _serialize_execution(exe, list(steps))


@router.get("/api/executions/{execution_id}/stream")
async def stream_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    exe = await db.scalar(select(Execution).where(Execution.id == execution_id, Execution.owner_id == current_user.id))
    if not exe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    steps = (await db.scalars(select(ExecutionStep).where(ExecutionStep.execution_id == exe.id))).all()
    payload = _serialize_execution(exe, list(steps))

    async def event_gen():
        yield f"data: {json.dumps(payload)}\n\n"
        await asyncio.sleep(0.05)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.post("/api/executions/{execution_id}/cancel")
async def cancel_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    exe = await db.scalar(select(Execution).where(Execution.id == execution_id, Execution.owner_id == current_user.id))
    if not exe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    exe.cancel_requested = True
    if exe.status in ("queued", "waiting_approval"):
        exe.status = "cancelled"
    await db.commit()
    await db.refresh(exe)
    return _serialize_execution(exe)


@router.post("/api/executions/{execution_id}/retry")
async def retry_execution_endpoint(
    execution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    exe = await retry_execution(db, execution_id, current_user.id)
    steps = (await db.scalars(select(ExecutionStep).where(ExecutionStep.execution_id == exe.id))).all()
    return _serialize_execution(exe, list(steps))
