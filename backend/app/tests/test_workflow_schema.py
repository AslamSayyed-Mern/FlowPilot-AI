import pytest
from pydantic import ValidationError

from app.workflow.schema import WorkflowDefinition
from app.workflow.templates import BUILTIN_TEMPLATES
from app.workflow.validator import validate_workflow


def test_builtin_templates_are_valid() -> None:
    assert len(BUILTIN_TEMPLATES) >= 4
    for key, tpl in BUILTIN_TEMPLATES.items():
        definition = WorkflowDefinition.model_validate(tpl["definition"])
        result = validate_workflow(definition)
        assert result.valid, f"Template {key} failed validation: {result.errors}"


def test_validator_rejects_unknown_node_type() -> None:
    definition = WorkflowDefinition.model_validate(
        {
            "schema_version": "1.0",
            "name": "Bad Node Workflow",
            "trigger": {"type": "trigger.manual", "config": {}},
            "nodes": [
                {"id": "n1", "type": "trigger.manual", "category": "trigger", "label": "Start"},
                {"id": "n2", "type": "action.exec_python", "category": "action", "label": "Arbitrary Code"},
            ],
            "edges": [{"id": "e1", "source": "n1", "target": "n2"}],
        }
    )
    res = validate_workflow(definition)
    assert not res.valid
    assert any(err.code == "UNSUPPORTED_NODE_TYPE" for err in res.errors)


def test_validator_rejects_cycles() -> None:
    definition = WorkflowDefinition.model_validate(
        {
            "schema_version": "1.0",
            "name": "Cycle Workflow",
            "trigger": {"type": "trigger.manual", "config": {}},
            "nodes": [
                {"id": "n1", "type": "trigger.manual", "category": "trigger", "label": "Start"},
                {"id": "n2", "type": "logic.transform", "category": "logic", "label": "Step A"},
                {"id": "n3", "type": "logic.transform", "category": "logic", "label": "Step B"},
            ],
            "edges": [
                {"id": "e1", "source": "n1", "target": "n2"},
                {"id": "e2", "source": "n2", "target": "n3"},
                {"id": "e3", "source": "n3", "target": "n2"},
            ],
        }
    )
    res = validate_workflow(definition)
    assert not res.valid
    assert any(err.code == "CIRCULAR_DEPENDENCY" for err in res.errors)


def test_schema_requires_at_least_one_node() -> None:
    with pytest.raises(ValidationError):
        WorkflowDefinition.model_validate(
            {
                "schema_version": "1.0",
                "name": "Empty",
                "trigger": {"type": "trigger.manual", "config": {}},
                "nodes": [],
                "edges": [],
            }
        )
