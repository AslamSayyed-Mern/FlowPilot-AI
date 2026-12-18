import hashlib
import hmac
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.models.webhook import WebhookEvent
from app.models.workflow import Workflow
from app.workflow.engine import start_execution

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.post("/{workflow_id}")
async def receive_webhook(
    workflow_id: UUID,
    request: Request,
    x_flowpilot_signature: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    if len(raw_body) > 512_000:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Webhook payload too large.")

    wf = await db.scalar(select(Workflow).where(Workflow.id == workflow_id))
    if not wf or not wf.owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")

    settings = get_settings()
    expected = hmac.new(settings.app_secret_key.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    sig_valid = bool(x_flowpilot_signature and hmac.compare_digest(x_flowpilot_signature, expected))

    payload = await request.json() if raw_body else {}
    event = WebhookEvent(
        workflow_id=wf.id,
        owner_id=wf.owner_id,
        payload=payload,
        signature_valid=sig_valid,
        processed=False,
        received_at=datetime.now(UTC),
    )
    db.add(event)
    await db.flush()

    if not sig_valid:
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature.")

    exe = await start_execution(
        db,
        wf.id,
        wf.owner_id,
        trigger_type="webhook",
        trigger_payload={"body": payload},
    )
    event.processed = True
    event.execution_id = exe.id
    await db.commit()
    return {"execution_id": str(exe.id), "status": exe.status}
