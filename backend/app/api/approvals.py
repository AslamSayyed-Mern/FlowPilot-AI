from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.approval import Approval
from app.models.user import User
from app.workflow.engine import resume_after_approval

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


class ApprovalDecisionRequest(BaseModel):
    note: str | None = None


@router.get("")
async def list_approvals(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.scalars(
            select(Approval).where(Approval.owner_id == current_user.id).order_by(Approval.created_at.desc())
        )
    ).all()
    return [
        {
            "id": str(r.id),
            "execution_id": str(r.execution_id),
            "workflow_id": str(r.workflow_id),
            "node_id": r.node_id,
            "action_description": r.action_description,
            "target_service": r.target_service,
            "risk_level": r.risk_level,
            "payload_preview": r.payload_preview,
            "status": r.status,
            "decision_note": r.decision_note,
            "decided_at": r.decided_at.isoformat() if r.decided_at else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/{approval_id}/approve")
async def approve_action(
    approval_id: UUID,
    body: ApprovalDecisionRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    note = body.note if body else None
    exe = await resume_after_approval(db, approval_id, current_user.id, approved=True, note=note)
    return {"approval_id": str(approval_id), "execution_id": str(exe.id), "execution_status": exe.status}


@router.post("/{approval_id}/reject")
async def reject_action(
    approval_id: UUID,
    body: ApprovalDecisionRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    note = body.note if body else None
    exe = await resume_after_approval(db, approval_id, current_user.id, approved=False, note=note)
    return {"approval_id": str(approval_id), "execution_id": str(exe.id), "execution_status": exe.status}
