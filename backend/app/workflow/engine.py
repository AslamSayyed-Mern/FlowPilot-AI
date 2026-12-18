import asyncio
import copy
import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers import FakeLLMProvider, get_llm_provider
from app.core.redaction import redact_value as redact_data
from app.integrations.adapters import get_adapter
from app.models.approval import Approval
from app.models.execution import Execution, ExecutionStep
from app.models.workflow import Workflow, WorkflowVersion
from app.services.integration_service import get_decrypted_credentials_for_user
from app.workflow.registry import get_node_meta
from app.workflow.schema import NodeSpec, WorkflowDefinition
from app.workflow.validator import validate_workflow

_TEMPLATE_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_.\-]+)\s*\}\}")


def resolve_path(context: dict[str, Any], path: str) -> Any:
    parts = path.split(".")
    curr: Any = context.get("nodes", {})
    if parts[0] == "trigger":
        curr = context.get("trigger", {})
        parts = parts[1:]
    elif parts[0] in curr:
        curr = curr[parts[0]]
        parts = parts[1:]
    else:
        return None

    for part in parts:
        if isinstance(curr, dict) and part in curr:
            curr = curr[part]
        else:
            return None
    return curr


def interpolate_value(val: Any, context: dict[str, Any]) -> Any:
    if isinstance(val, str):
        full = _TEMPLATE_RE.fullmatch(val.strip())
        if full:
            resolved = resolve_path(context, full.group(1))
            return resolved if resolved is not None else val
        return _TEMPLATE_RE.sub(lambda m: str(resolve_path(context, m.group(1)) or ""), val)
    if isinstance(val, dict):
        return {k: interpolate_value(v, context) for k, v in val.items()}
    if isinstance(val, list):
        return [interpolate_value(v, context) for v in val]
    return val


def _evaluate_condition(config: dict[str, Any], context: dict[str, Any]) -> bool:
    field_path = str(config.get("field", ""))
    op = str(config.get("operator", "eq")).lower()
    expected = config.get("value")
    actual = resolve_path(context, field_path)

    if op in ("gt", "gte", "lt", "lte"):
        try:
            a_num = float(str(actual).replace(",", "").replace("₹", "").replace("$", "").strip())
            e_num = float(str(expected).replace(",", "").replace("₹", "").replace("$", "").strip())
        except (TypeError, ValueError):
            return False
        if op == "gt":
            return a_num > e_num
        if op == "gte":
            return a_num >= e_num
        if op == "lt":
            return a_num < e_num
        return a_num <= e_num
    if op == "contains":
        return str(expected).lower() in str(actual or "").lower()
    if op == "neq":
        return actual != expected
    return actual == expected


async def _execute_node_handler(
    db: AsyncSession,
    owner_id: UUID,
    node: NodeSpec,
    resolved_config: dict[str, Any],
    context: dict[str, Any],
    *,
    is_test: bool,
) -> dict[str, Any]:
    if node.category == "trigger":
        return copy.deepcopy(context.get("trigger", {}))

    if node.type in ("ai.extract", "ai.classify", "ai.summarize"):
        raw_text = str(
            resolved_config.get("text")
            or resolved_config.get("content")
            or context.get("last_output", {}).get("extracted_text")
            or context.get("trigger", {}).get("body")
            or context.get("last_output")
            or context.get("trigger")
            or ""
        )
        llm = get_llm_provider()
        if not isinstance(llm, FakeLLMProvider):
            res = await llm.run_ai_node(node.type, resolved_config, raw_text)
            if res:
                return res

    if node.type == "ai.extract":
        raw_text = str(
            resolved_config.get("text")
            or context.get("last_output", {}).get("extracted_text")
            or context.get("trigger", {}).get("body")
            or ""
        )
        fields = resolved_config.get("fields") or []
        extracted: dict[str, Any] = {}
        aliases = {
            "vendor_name": r"(?:vendor\s*name|vendor)",
            "invoice_number": r"(?:invoice\s*no\.?|invoice\s*number)",
            "invoice_date": r"(?:invoice\s*date|date)",
            "total_amount": r"(?:total\s*amount|total)",
        }
        for f in fields:
            label_pat = aliases.get(f, re.escape(f.replace("_", " ")))
            pattern = re.compile(rf"{label_pat}\s*[:\-]\s*([^|\n]+)", re.IGNORECASE)
            m = pattern.search(raw_text)
            if m:
                val = m.group(1).strip()
                extracted[f] = float(val) if f in ("total_amount", "amount", "total") and re.fullmatch(r"[\d.]+", val) else val
            else:
                extracted[f] = f"sample_{f}"
        return {"extracted": extracted}

    if node.type == "ai.classify":
        categories = resolved_config.get("categories") or ["general"]
        text = str(context.get("trigger", {}).get("body") or context.get("last_output") or "").lower()
        chosen = next((c for c in categories if str(c).lower() in text), categories[0])
        return {"category": chosen, "confidence": 0.92}

    if node.type == "ai.summarize":
        content = str(resolved_config.get("content") or context.get("last_output") or context.get("trigger") or "")
        return {"summary": f"Summary: {content[:180]}"}

    if node.type == "logic.transform":
        last = context.get("last_output", {})
        data = last.get("extracted") if isinstance(last, dict) and "extracted" in last else last
        if isinstance(data, dict) and "body" in data and isinstance(data["body"], dict):
            data = data["body"]
        if not isinstance(data, dict):
            data = {"value": data}
        required = resolved_config.get("required_fields") or []
        missing = [f for f in required if not data.get(f)]
        if missing:
            raise ValueError(f"Validation failed — missing required fields: {', '.join(missing)}")
        return {"valid": True, "data": data}

    if node.type == "logic.condition":
        matched = _evaluate_condition(resolved_config, context)
        return {"matched": matched}

    meta = get_node_meta(node.type)
    if meta and meta.integration:
        adapter = get_adapter(meta.integration)
        if not adapter:
            raise ValueError(f"No adapter registered for '{meta.integration}'.")
        creds = None if is_test else await get_decrypted_credentials_for_user(db, owner_id, meta.integration)
        return await adapter.execute_action(
            node.type,
            resolved_config,
            context,
            creds,
            use_mock=is_test or creds is None or bool(creds.get("mock")),
        )

    raise ValueError(f"Unsupported node type '{node.type}'.")


def _build_next_map(definition: WorkflowDefinition) -> dict[str, list[tuple[str, str | None]]]:
    nxt: dict[str, list[tuple[str, str | None]]] = {}
    for edge in definition.edges:
        nxt.setdefault(edge.source, []).append((edge.target, edge.condition_branch))
    return nxt


async def start_execution(
    db: AsyncSession,
    workflow_id: UUID,
    owner_id: UUID,
    *,
    trigger_type: str = "manual",
    trigger_payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> Execution:
    if idempotency_key:
        existing = await db.scalar(
            select(Execution).where(Execution.idempotency_key == idempotency_key, Execution.owner_id == owner_id)
        )
        if existing:
            return existing

    wf = await db.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == owner_id))
    if not wf or not wf.current_version_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")

    ver = await db.scalar(select(WorkflowVersion).where(WorkflowVersion.id == wf.current_version_id))
    if not ver:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Workflow version missing.")

    definition = WorkflowDefinition.model_validate(ver.definition)
    val = validate_workflow(definition)
    if not val.valid:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=val.errors[0].message)

    sample_payload = trigger_payload or {
        "from": "billing@acme.example",
        "subject": "Invoice INV-1042",
        "body": "Vendor: Acme Cloud Pvt Ltd | Invoice No: INV-1042 | Date: 2026-12-15 | Total: 14500",
        "attachments": [
            {
                "filename": "invoice_1042.pdf",
                "text": "Vendor: Acme Cloud Pvt Ltd | Invoice No: INV-1042 | Date: 2026-12-15 | Total: 14500",
            }
        ],
    }

    now = datetime.now(UTC)
    execution = Execution(
        workflow_id=wf.id,
        workflow_version_id=ver.id,
        owner_id=owner_id,
        status="running",
        trigger_type=trigger_type,
        trigger_payload=redact_data(sample_payload),
        context={"trigger": sample_payload, "nodes": {}, "last_output": {}},
        idempotency_key=idempotency_key,
        started_at=now,
        created_at=now,
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    trigger_node = next(n for n in definition.nodes if n.category == "trigger")
    return await _run_from_node(db, execution, definition, trigger_node.id, is_test=(trigger_type == "test"))


async def resume_after_approval(
    db: AsyncSession,
    approval_id: UUID,
    owner_id: UUID,
    *,
    approved: bool,
    note: str | None = None,
) -> Execution:
    approval = await db.scalar(select(Approval).where(Approval.id == approval_id, Approval.owner_id == owner_id))
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found.")
    if approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Approval has already been decided.")

    execution = await db.scalar(select(Execution).where(Execution.id == approval.execution_id, Execution.owner_id == owner_id))
    step = await db.scalar(select(ExecutionStep).where(ExecutionStep.id == approval.execution_step_id))
    ver = await db.scalar(select(WorkflowVersion).where(WorkflowVersion.id == execution.workflow_version_id))
    definition = WorkflowDefinition.model_validate(ver.definition)

    now = datetime.now(UTC)
    approval.status = "approved" if approved else "rejected"
    approval.decided_by = owner_id
    approval.decided_at = now
    approval.decision_note = note

    if not approved:
        if step:
            step.status = "skipped"
            step.completed_at = now
        execution.status = "rejected"
        execution.completed_at = now
        await db.commit()
        await db.refresh(execution)
        return execution

    execution.status = "running"
    await db.commit()
    return await _run_from_node(
        db,
        execution,
        definition,
        approval.node_id,
        is_test=(execution.trigger_type == "test"),
        approved_node_id=approval.node_id,
        existing_waiting_step=step,
    )


async def retry_execution(db: AsyncSession, execution_id: UUID, owner_id: UUID) -> Execution:
    execution = await db.scalar(select(Execution).where(Execution.id == execution_id, Execution.owner_id == owner_id))
    if not execution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    if execution.status not in ("failed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only failed or cancelled executions can be retried.")

    ver = await db.scalar(select(WorkflowVersion).where(WorkflowVersion.id == execution.workflow_version_id))
    definition = WorkflowDefinition.model_validate(ver.definition)

    start_node_id = execution.current_node_id or next(n.id for n in definition.nodes if n.category == "trigger")
    execution.status = "running"
    execution.error_summary = None
    execution.cancel_requested = False
    await db.commit()
    return await _run_from_node(
        db,
        execution,
        definition,
        start_node_id,
        is_test=(execution.trigger_type == "test"),
    )


async def _run_from_node(
    db: AsyncSession,
    execution: Execution,
    definition: WorkflowDefinition,
    start_node_id: str,
    *,
    is_test: bool,
    approved_node_id: str | None = None,
    existing_waiting_step: ExecutionStep | None = None,
) -> Execution:
    node_map = {n.id: n for n in definition.nodes}
    next_map = _build_next_map(definition)
    context: dict[str, Any] = copy.deepcopy(execution.context or {"trigger": {}, "nodes": {}, "last_output": {}})
    queue: list[str] = [start_node_id]

    while queue:
        await db.refresh(execution)
        if execution.cancel_requested:
            execution.status = "cancelled"
            execution.completed_at = datetime.now(UTC)
            await db.commit()
            return execution

        node_id = queue.pop(0)
        node = node_map.get(node_id)
        if not node:
            continue

        execution.current_node_id = node_id
        resolved_cfg = interpolate_value(node.config, context)

        # Idempotency check: skip committed side effects on retry
        committed = await db.scalar(
            select(ExecutionStep).where(
                ExecutionStep.execution_id == execution.id,
                ExecutionStep.node_id == node_id,
                ExecutionStep.side_effect_committed.is_(True),
            )
        )
        if committed:
            queue.extend(_pick_next_nodes(next_map.get(node_id, []), context["nodes"].get(node_id, {})))
            continue

        # Human approval gate
        if node.approval.requires_approval and node_id != approved_node_id:
            now = datetime.now(UTC)
            step = ExecutionStep(
                execution_id=execution.id,
                node_id=node.id,
                node_type=node.type,
                status="waiting_approval",
                attempt=1,
                input_redacted=redact_data(resolved_cfg),
                started_at=now,
            )
            db.add(step)
            await db.flush()

            meta = get_node_meta(node.type)
            db.add(
                Approval(
                    execution_id=execution.id,
                    execution_step_id=step.id,
                    workflow_id=execution.workflow_id,
                    owner_id=execution.owner_id,
                    node_id=node.id,
                    action_description=node.approval.description or f"Execute {node.label}",
                    target_service=meta.integration if meta and meta.integration else node.type,
                    risk_level=node.approval.risk_level,
                    payload_preview=redact_data(resolved_cfg),
                    status="pending",
                    created_at=now,
                )
            )
            execution.status = "waiting_approval"
            execution.context = context
            await db.commit()
            await db.refresh(execution)
            return execution

        step = existing_waiting_step if (existing_waiting_step and node_id == approved_node_id) else ExecutionStep(
            execution_id=execution.id,
            node_id=node.id,
            node_type=node.type,
            status="running",
            attempt=1,
            input_redacted=redact_data(resolved_cfg),
            started_at=datetime.now(UTC),
        )
        if step.id is None:
            # Find next attempt number if retrying failed node
            prev_attempts = (
                await db.scalars(
                    select(ExecutionStep).where(ExecutionStep.execution_id == execution.id, ExecutionStep.node_id == node.id)
                )
            ).all()
            step.attempt = len(prev_attempts) + 1
            db.add(step)
        else:
            step.status = "running"

        last_err: Exception | None = None
        output: dict[str, Any] | None = None
        for attempt_idx in range(node.retry.max_attempts):
            try:
                output = await asyncio.wait_for(
                    _execute_node_handler(db, execution.owner_id, node, resolved_cfg, context, is_test=is_test),
                    timeout=float(node.timeout_seconds),
                )
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                step.retry_count = attempt_idx

        if last_err is not None or output is None:
            step.status = "failed"
            step.error_message = str(last_err)
            step.completed_at = datetime.now(UTC)
            execution.status = "failed"
            execution.error_summary = f"Node '{node.label}' failed: {last_err}"
            execution.context = context
            execution.completed_at = datetime.now(UTC)
            await db.commit()
            await db.refresh(execution)
            return execution

        step.status = "success"
        step.output_redacted = redact_data(output)
        step.side_effect_committed = node.category == "action"
        step.completed_at = datetime.now(UTC)

        context.setdefault("nodes", {})[node.id] = output
        context["last_output"] = output
        execution.context = context
        await db.commit()

        queue.extend(_pick_next_nodes(next_map.get(node.id, []), output))

    now = datetime.now(UTC)
    execution.status = "completed"
    execution.completed_at = now
    if execution.started_at:
        started = execution.started_at if execution.started_at.tzinfo else execution.started_at.replace(tzinfo=UTC)
        execution.duration_ms = int((now - started).total_seconds() * 1000)
    await db.commit()
    await db.refresh(execution)
    return execution


def _pick_next_nodes(edges: list[tuple[str, str | None]], output: dict[str, Any]) -> list[str]:
    if not edges:
        return []
    matched = output.get("matched")
    if isinstance(matched, bool):
        branch = "true" if matched else "false"
        picked = [target for target, cond in edges if cond == branch or cond is None]
        return picked
    return [target for target, _ in edges]
