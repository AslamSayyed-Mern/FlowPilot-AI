from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


NodeCategory = Literal["trigger", "action", "condition", "logic", "ai"]
RiskLevel = Literal["low", "medium", "high"]


class Position(BaseModel):
    x: float = 0.0
    y: float = 0.0


class RetryPolicy(BaseModel):
    max_attempts: int = Field(default=3, ge=1, le=10)
    backoff_seconds: int = Field(default=2, ge=0, le=300)


class ApprovalPolicy(BaseModel):
    requires_approval: bool = False
    risk_level: RiskLevel = "medium"
    description: str | None = None


class NodeSpec(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    type: str = Field(min_length=1, max_length=64)
    category: NodeCategory
    label: str = Field(min_length=1, max_length=160)
    position: Position = Field(default_factory=Position)
    config: dict[str, Any] = Field(default_factory=dict)
    retry: RetryPolicy = Field(default_factory=RetryPolicy)
    timeout_seconds: int = Field(default=30, ge=1, le=600)
    approval: ApprovalPolicy = Field(default_factory=ApprovalPolicy)


class EdgeSpec(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=1, max_length=128)
    target: str = Field(min_length=1, max_length=128)
    condition_branch: Literal["true", "false"] | None = None
    label: str | None = None


class TriggerConfig(BaseModel):
    type: str = Field(min_length=1, max_length=64)
    schedule_kind: Literal["hourly", "daily", "weekly", "cron"] | None = None
    cron_expr: str | None = None
    timezone: str = "UTC"
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowDefinition(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    trigger: TriggerConfig
    nodes: list[NodeSpec] = Field(min_length=1)
    edges: list[EdgeSpec] = Field(default_factory=list)


class ValidationIssue(BaseModel):
    severity: Literal["error", "warning"] = "error"
    node_id: str | None = None
    code: str
    message: str


class ValidationResult(BaseModel):
    valid: bool
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    definition: WorkflowDefinition
    notes: str | None = None


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    definition: WorkflowDefinition | None = None
    notes: str | None = None


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    status: str
    is_template: bool
    template_key: str | None
    current_version_id: UUID | None
    definition: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
