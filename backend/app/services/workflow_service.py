from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import Workflow, WorkflowVersion
from app.workflow.schema import WorkflowCreate, WorkflowDefinition, WorkflowUpdate
from app.workflow.templates import BUILTIN_TEMPLATES
from app.workflow.validator import validate_workflow


async def list_workflows(db: AsyncSession, owner_id: UUID) -> list[dict]:
    rows = (
        await db.scalars(
            select(Workflow)
            .where(Workflow.owner_id == owner_id, Workflow.is_template.is_(False))
            .order_by(Workflow.updated_at.desc())
        )
    ).all()
    result = []
    for wf in rows:
        definition = await _get_current_definition(db, wf.current_version_id)
        result.append(_serialize_workflow(wf, definition))
    return result


async def get_workflow_owned(db: AsyncSession, workflow_id: UUID, owner_id: UUID) -> tuple[Workflow, dict | None]:
    wf = await db.scalar(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == owner_id)
    )
    if not wf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    definition = await _get_current_definition(db, wf.current_version_id)
    return wf, definition


async def create_workflow(db: AsyncSession, owner_id: UUID, payload: WorkflowCreate) -> dict:
    wf = Workflow(
        owner_id=owner_id,
        name=payload.name.strip(),
        description=payload.description,
        status="draft",
        is_template=False,
    )
    db.add(wf)
    await db.flush()

    version = WorkflowVersion(
        workflow_id=wf.id,
        version_number=1,
        definition=payload.definition.model_dump(),
        created_by=owner_id,
        notes=payload.notes or "Initial version",
    )
    db.add(version)
    await db.flush()

    wf.current_version_id = version.id
    await db.commit()
    await db.refresh(wf)
    return _serialize_workflow(wf, version.definition)


async def update_workflow(db: AsyncSession, workflow_id: UUID, owner_id: UUID, payload: WorkflowUpdate) -> dict:
    wf, current_def = await get_workflow_owned(db, workflow_id, owner_id)

    if payload.name is not None:
        wf.name = payload.name.strip()
    if payload.description is not None:
        wf.description = payload.description

    if payload.definition is not None:
        latest_ver = await db.scalar(
            select(WorkflowVersion)
            .where(WorkflowVersion.workflow_id == wf.id)
            .order_by(WorkflowVersion.version_number.desc())
        )
        next_num = (latest_ver.version_number + 1) if latest_ver else 1
        version = WorkflowVersion(
            workflow_id=wf.id,
            version_number=next_num,
            definition=payload.definition.model_dump(),
            created_by=owner_id,
            notes=payload.notes or f"Version {next_num}",
        )
        db.add(version)
        await db.flush()
        wf.current_version_id = version.id
        current_def = version.definition

    await db.commit()
    await db.refresh(wf)
    return _serialize_workflow(wf, current_def)


async def delete_workflow(db: AsyncSession, workflow_id: UUID, owner_id: UUID) -> None:
    wf, _ = await get_workflow_owned(db, workflow_id, owner_id)
    await db.delete(wf)
    await db.commit()


async def clone_template(db: AsyncSession, template_key: str, owner_id: UUID) -> dict:
    tpl = BUILTIN_TEMPLATES.get(template_key)
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")
    definition = WorkflowDefinition.model_validate(tpl["definition"])
    return await create_workflow(
        db,
        owner_id,
        WorkflowCreate(
            name=tpl["name"],
            description=tpl["description"],
            definition=definition,
            notes=f"Cloned from template '{template_key}'",
        ),
    )


async def validate_owned_workflow(db: AsyncSession, workflow_id: UUID, owner_id: UUID) -> dict:
    _, definition = await get_workflow_owned(db, workflow_id, owner_id)
    if not definition:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Workflow has no definition.")
    parsed = WorkflowDefinition.model_validate(definition)
    return validate_workflow(parsed).model_dump()


async def _get_current_definition(db: AsyncSession, version_id: UUID | None) -> dict | None:
    if not version_id:
        return None
    ver = await db.scalar(select(WorkflowVersion).where(WorkflowVersion.id == version_id))
    return ver.definition if ver else None


def _serialize_workflow(wf: Workflow, definition: dict | None) -> dict:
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
