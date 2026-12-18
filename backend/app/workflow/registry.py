from dataclasses import dataclass, field
from typing import Any

from app.workflow.schema import NodeCategory


@dataclass(frozen=True)
class NodeTypeMeta:
    type: str
    category: NodeCategory
    label: str
    description: str
    integration: str | None = None
    requires_approval_default: bool = False
    required_config: tuple[str, ...] = ()
    config_schema: dict[str, Any] = field(default_factory=dict)
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "category": self.category,
            "label": self.label,
            "description": self.description,
            "integration": self.integration,
            "requires_approval_default": self.requires_approval_default,
            "required_config": list(self.required_config),
            "config_schema": self.config_schema,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
        }


NODE_REGISTRY: dict[str, NodeTypeMeta] = {
    # Triggers
    "trigger.manual": NodeTypeMeta(
        type="trigger.manual",
        category="trigger",
        label="Manual Trigger",
        description="Starts the workflow manually or via test run with optional sample payload.",
        output_schema={"payload": "object"},
    ),
    "trigger.gmail": NodeTypeMeta(
        type="trigger.gmail",
        category="trigger",
        label="Gmail Trigger",
        description="Triggers when a matching email arrives in Gmail.",
        integration="gmail",
        config_schema={"query": "string", "include_attachments": "boolean"},
        output_schema={"message_id": "string", "from": "string", "subject": "string", "body": "string", "attachments": "array"},
    ),
    "trigger.webhook": NodeTypeMeta(
        type="trigger.webhook",
        category="trigger",
        label="Webhook Trigger",
        description="Triggers when an inbound signed HTTP webhook is received.",
        integration="webhook",
        output_schema={"headers": "object", "body": "object"},
    ),
    "trigger.schedule": NodeTypeMeta(
        type="trigger.schedule",
        category="trigger",
        label="Schedule Trigger",
        description="Triggers on a recurring hourly, daily, or weekly schedule.",
        config_schema={"kind": "string", "timezone": "string"},
        output_schema={"scheduled_at": "string"},
    ),
    # AI Nodes
    "ai.extract": NodeTypeMeta(
        type="ai.extract",
        category="ai",
        label="AI Data Extractor",
        description="Extracts structured fields from text or documents.",
        required_config=("fields",),
        config_schema={"fields": "array", "instructions": "string"},
        input_schema={"text": "string"},
        output_schema={"extracted": "object"},
    ),
    "ai.classify": NodeTypeMeta(
        type="ai.classify",
        category="ai",
        label="AI Classifier",
        description="Classifies incoming text into predefined categories.",
        required_config=("categories",),
        config_schema={"categories": "array"},
        input_schema={"text": "string"},
        output_schema={"category": "string", "confidence": "number"},
    ),
    "ai.summarize": NodeTypeMeta(
        type="ai.summarize",
        category="ai",
        label="AI Summarizer",
        description="Generates a concise summary or report from input data.",
        config_schema={"style": "string", "max_words": "number"},
        input_schema={"content": "string"},
        output_schema={"summary": "string"},
    ),
    # Logic / Condition Nodes
    "logic.condition": NodeTypeMeta(
        type="logic.condition",
        category="condition",
        label="Condition (If / Else)",
        description="Routes execution along true or false branch based on a field comparison.",
        required_config=("field", "operator"),
        config_schema={"field": "string", "operator": "string", "value": "any"},
        output_schema={"matched": "boolean"},
    ),
    "logic.transform": NodeTypeMeta(
        type="logic.transform",
        category="logic",
        label="Transform / Validate",
        description="Validates required fields and maps data into a normalized object.",
        config_schema={"required_fields": "array", "mapping": "object"},
        output_schema={"valid": "boolean", "data": "object"},
    ),
    # Action Nodes
    "action.gmail.extract_attachments": NodeTypeMeta(
        type="action.gmail.extract_attachments",
        category="action",
        label="Extract Gmail Attachments",
        description="Extracts attachment text/metadata from a Gmail message.",
        integration="gmail",
        output_schema={"attachments": "array", "extracted_text": "string"},
    ),
    "action.gmail.send": NodeTypeMeta(
        type="action.gmail.send",
        category="action",
        label="Send Gmail Email",
        description="Sends an email via connected Gmail account.",
        integration="gmail",
        requires_approval_default=True,
        required_config=("to", "subject"),
        config_schema={"to": "string", "subject": "string", "body": "string"},
        output_schema={"message_id": "string", "sent": "boolean"},
    ),
    "action.sheets.append_row": NodeTypeMeta(
        type="action.sheets.append_row",
        category="action",
        label="Append Row to Google Sheets",
        description="Appends a structured row to a Google Sheets spreadsheet.",
        integration="google_sheets",
        requires_approval_default=True,
        required_config=("spreadsheet_id", "sheet_name"),
        config_schema={"spreadsheet_id": "string", "sheet_name": "string", "values": "object"},
        output_schema={"updated_range": "string"},
    ),
    "action.drive.upload": NodeTypeMeta(
        type="action.drive.upload",
        category="action",
        label="Upload to Google Drive",
        description="Uploads a file or report to Google Drive.",
        integration="google_drive",
        requires_approval_default=True,
        required_config=("file_name",),
        config_schema={"folder_id": "string", "file_name": "string", "content": "string"},
        output_schema={"file_id": "string", "web_view_link": "string"},
    ),
    "action.telegram.send": NodeTypeMeta(
        type="action.telegram.send",
        category="action",
        label="Send Telegram Message",
        description="Sends a notification message via Telegram Bot.",
        integration="telegram",
        requires_approval_default=False,
        required_config=("message",),
        config_schema={"chat_id": "string", "message": "string"},
        output_schema={"message_id": "string", "delivered": "boolean"},
    ),
    "action.http.request": NodeTypeMeta(
        type="action.http.request",
        category="action",
        label="HTTP Request",
        description="Calls an external HTTPS API endpoint (SSRF-protected).",
        integration="webhook",
        requires_approval_default=True,
        required_config=("url", "method"),
        config_schema={"url": "string", "method": "string", "headers": "object", "body": "object"},
        output_schema={"status_code": "number", "body": "any"},
    ),
}


def get_node_meta(node_type: str) -> NodeTypeMeta | None:
    return NODE_REGISTRY.get(node_type)


def list_registered_nodes() -> list[dict[str, Any]]:
    return [meta.to_dict() for meta in NODE_REGISTRY.values()]
