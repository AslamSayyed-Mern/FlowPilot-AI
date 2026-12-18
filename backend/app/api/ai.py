from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.planner import explain_existing_workflow, plan_workflow, refine_existing_workflow
from app.ai.providers import get_llm_provider, get_runtime_ai_status, set_runtime_ai_config
from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.execution import Execution, ExecutionStep
from app.models.user import User
from app.models.workflow import WorkflowVersion

router = APIRouter(prefix="/api/ai", tags=["ai"])


class GenerateRequest(BaseModel):
    instruction: str = Field(min_length=5, max_length=4000)


class RefineRequest(BaseModel):
    definition: dict[str, Any]
    instruction: str = Field(min_length=3, max_length=2000)


class ExplainRequest(BaseModel):
    definition: dict[str, Any]


class TroubleshootRequest(BaseModel):
    execution_id: UUID
    question: str = Field(default="Why did my workflow fail?", max_length=1000)


class AIConfigRequest(BaseModel):
    provider: str = Field(pattern="^(fake|gemini|openai)$")
    api_key: str | None = Field(default=None, max_length=500)


@router.get("/config")
async def get_ai_config(current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    return get_runtime_ai_status()


@router.post("/config")
async def update_ai_config(
    payload: AIConfigRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    set_runtime_ai_config(payload.provider, payload.api_key)
    return get_runtime_ai_status()


@router.post("/generate")
async def ai_generate(
    payload: GenerateRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return await plan_workflow(payload.instruction)


@router.post("/refine")
async def ai_refine(
    payload: RefineRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return await refine_existing_workflow(payload.definition, payload.instruction)


@router.post("/explain")
async def ai_explain(
    payload: ExplainRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    explanation = await explain_existing_workflow(payload.definition)
    return {"explanation": explanation}


@router.post("/troubleshoot")
async def ai_troubleshoot(
    payload: TroubleshootRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    exe = await db.scalar(
        select(Execution).where(Execution.id == payload.execution_id, Execution.owner_id == current_user.id)
    )
    if not exe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")

    ver = await db.scalar(select(WorkflowVersion).where(WorkflowVersion.id == exe.workflow_version_id))
    steps = (await db.scalars(select(ExecutionStep).where(ExecutionStep.execution_id == exe.id))).all()
    summary = {
        "status": exe.status,
        "error_summary": exe.error_summary,
        "steps": [
            {
                "node_id": s.node_id,
                "node_type": s.node_type,
                "status": s.status,
                "error_message": s.error_message,
                "retry_count": s.retry_count,
            }
            for s in steps
        ],
    }
    return await get_llm_provider().troubleshoot(ver.definition if ver else {}, summary, payload.question)
