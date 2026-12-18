from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.user import User
from app.services.workflow_service import (
    clone_template,
    create_workflow,
    delete_workflow,
    get_workflow_owned,
    list_workflows,
    update_workflow,
    validate_owned_workflow,
)
from app.workflow.registry import list_registered_nodes
from app.workflow.schema import ValidationResult, WorkflowCreate, WorkflowResponse, WorkflowUpdate
from app.workflow.templates import BUILTIN_TEMPLATES

router = APIRouter(tags=["workflows"])


@router.get("/api/nodes")
async def get_nodes(current_user: User = Depends(get_current_user)) -> list[dict]:
    return list_registered_nodes()


@router.get("/api/templates")
async def get_templates(current_user: User = Depends(get_current_user)) -> list[dict]:
    return [
        {
            "template_key": key,
            "name": tpl["name"],
            "description": tpl["description"],
            "definition": tpl["definition"],
        }
        for key, tpl in BUILTIN_TEMPLATES.items()
    ]


@router.post("/api/templates/{template_key}/clone", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def clone_workflow_template(
    template_key: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await clone_template(db, template_key, current_user.id)


@router.get("/api/workflows", response_model=list[WorkflowResponse])
async def list_my_workflows(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await list_workflows(db, current_user.id)


@router.post("/api/workflows", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_new_workflow(
    payload: WorkflowCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await create_workflow(db, current_user.id, payload)


@router.get("/api/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_single_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    wf, definition = await get_workflow_owned(db, workflow_id, current_user.id)
    return {
        "id": wf.id,
        "name": wf.name,
        "description": wf.description,
        "status": wf.status,
        "is_template": wf.is_template,
        "template_key": wf.template_key,
        "current_version_id": wf.current_version_id,
        "definition": definition,
        "created_at": wf.created_at,
        "updated_at": wf.updated_at,
    }


@router.put("/api/workflows/{workflow_id}", response_model=WorkflowResponse)
async def update_existing_workflow(
    workflow_id: UUID,
    payload: WorkflowUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await update_workflow(db, workflow_id, current_user.id, payload)


@router.delete("/api/workflows/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_existing_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_workflow(db, workflow_id, current_user.id)


@router.post("/api/workflows/{workflow_id}/validate", response_model=ValidationResult)
async def validate_workflow_endpoint(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await validate_owned_workflow(db, workflow_id, current_user.id)
