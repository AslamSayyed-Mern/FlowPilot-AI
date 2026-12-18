from typing import Any

from fastapi import HTTPException, status
from pydantic import ValidationError

from app.ai.providers import LLMProvider, get_llm_provider
from app.workflow.schema import ValidationResult, WorkflowDefinition
from app.workflow.validator import validate_workflow


async def plan_workflow(
    instruction: str,
    *,
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    if not instruction or len(instruction.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a clearer automation instruction.",
        )

    llm = provider or get_llm_provider()
    raw = await llm.generate_workflow(instruction.strip())
    return _validate_ai_output(raw)


async def refine_existing_workflow(
    existing_definition: dict[str, Any],
    instruction: str,
    *,
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    llm = provider or get_llm_provider()
    raw = await llm.refine_workflow(existing_definition, instruction.strip())
    return _validate_ai_output(raw)


async def explain_existing_workflow(
    definition: dict[str, Any],
    *,
    provider: LLMProvider | None = None,
) -> str:
    llm = provider or get_llm_provider()
    return await llm.explain_workflow(definition)


def _validate_ai_output(raw: dict[str, Any]) -> dict[str, Any]:
    workflow_raw = raw.get("workflow")
    if not isinstance(workflow_raw, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="AI output did not include a structured workflow object.",
        )

    try:
        definition = WorkflowDefinition.model_validate(workflow_raw)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"AI generated an invalid workflow schema: {exc.errors()[0]['msg']}",
        ) from exc

    validation: ValidationResult = validate_workflow(definition)
    return {
        "definition": definition.model_dump(),
        "validation": validation.model_dump(),
        "explanation": str(raw.get("explanation", "")),
        "clarifications": list(raw.get("clarifications", [])),
    }
