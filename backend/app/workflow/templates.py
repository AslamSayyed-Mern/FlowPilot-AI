from typing import Any


BUILTIN_TEMPLATES: dict[str, dict[str, Any]] = {
    "invoice_processing": {
        "name": "Invoice Processing",
        "description": "Extract vendor, invoice number, date, and total from Gmail invoices, validate, log to Google Sheets, and notify on Telegram.",
        "definition": {
            "schema_version": "1.0",
            "name": "Invoice Processing",
            "description": "Gmail trigger -> Attachment extraction -> AI extraction -> Validation -> Google Sheets -> Telegram notification.",
            "trigger": {"type": "trigger.gmail", "config": {"query": "subject:invoice has:attachment", "include_attachments": True}},
            "nodes": [
                {"id": "n1", "type": "trigger.gmail", "category": "trigger", "label": "Gmail Invoice Received", "position": {"x": 80, "y": 140}, "config": {"query": "subject:invoice"}},
                {"id": "n2", "type": "action.gmail.extract_attachments", "category": "action", "label": "Extract Attachment", "position": {"x": 340, "y": 140}, "config": {}},
                {"id": "n3", "type": "ai.extract", "category": "ai", "label": "Extract Invoice Fields", "position": {"x": 600, "y": 140}, "config": {"fields": ["vendor_name", "invoice_number", "invoice_date", "total_amount"]}},
                {"id": "n4", "type": "logic.transform", "category": "logic", "label": "Validate Invoice Data", "position": {"x": 860, "y": 140}, "config": {"required_fields": ["vendor_name", "invoice_number", "total_amount"]}},
                {"id": "n5", "type": "action.sheets.append_row", "category": "action", "label": "Append to Google Sheets", "position": {"x": 1120, "y": 140}, "config": {"spreadsheet_id": "demo-invoices-sheet", "sheet_name": "Invoices"}, "approval": {"requires_approval": True, "risk_level": "medium", "description": "Append extracted invoice row to Google Sheets"}},
                {"id": "n6", "type": "action.telegram.send", "category": "action", "label": "Notify on Telegram", "position": {"x": 1380, "y": 140}, "config": {"chat_id": "default", "message": "Invoice {{n3.extracted.invoice_number}} from {{n3.extracted.vendor_name}} ({{n3.extracted.total_amount}}) logged."}},
            ],
            "edges": [
                {"id": "e1", "source": "n1", "target": "n2"},
                {"id": "e2", "source": "n2", "target": "n3"},
                {"id": "e3", "source": "n3", "target": "n4"},
                {"id": "e4", "source": "n4", "target": "n5"},
                {"id": "e5", "source": "n5", "target": "n6"},
            ],
        },
    },
    "lead_management": {
        "name": "Lead Management",
        "description": "Capture inbound webhook leads, validate fields, normalize data, store in Google Sheets, and alert on Telegram.",
        "definition": {
            "schema_version": "1.0",
            "name": "Lead Management",
            "description": "Webhook trigger -> Validate incoming lead -> Transform data -> Save lead -> Notify user.",
            "trigger": {"type": "trigger.webhook", "config": {}},
            "nodes": [
                {"id": "n1", "type": "trigger.webhook", "category": "trigger", "label": "Inbound Lead Webhook", "position": {"x": 80, "y": 140}, "config": {}},
                {"id": "n2", "type": "logic.transform", "category": "logic", "label": "Validate & Normalize Lead", "position": {"x": 360, "y": 140}, "config": {"required_fields": ["email", "name"]}},
                {"id": "n3", "type": "action.sheets.append_row", "category": "action", "label": "Save Lead to Sheets", "position": {"x": 640, "y": 140}, "config": {"spreadsheet_id": "demo-leads-sheet", "sheet_name": "Leads"}, "approval": {"requires_approval": False, "risk_level": "low"}},
                {"id": "n4", "type": "action.telegram.send", "category": "action", "label": "Notify Sales Team", "position": {"x": 920, "y": 140}, "config": {"chat_id": "sales", "message": "New lead received: {{n1.body.name}} ({{n1.body.email}})"}},
            ],
            "edges": [
                {"id": "e1", "source": "n1", "target": "n2"},
                {"id": "e2", "source": "n2", "target": "n3"},
                {"id": "e3", "source": "n3", "target": "n4"},
            ],
        },
    },
    "email_notification": {
        "name": "Email Notification",
        "description": "Classify incoming Gmail messages, summarize content, request human approval, and send a Telegram notification.",
        "definition": {
            "schema_version": "1.0",
            "name": "Email Notification",
            "description": "Gmail trigger -> Classify content -> Generate summary -> Request approval -> Send notification.",
            "trigger": {"type": "trigger.gmail", "config": {"query": "is:unread"}},
            "nodes": [
                {"id": "n1", "type": "trigger.gmail", "category": "trigger", "label": "Unread Email Trigger", "position": {"x": 80, "y": 140}, "config": {"query": "is:unread"}},
                {"id": "n2", "type": "ai.classify", "category": "ai", "label": "Classify Email", "position": {"x": 350, "y": 140}, "config": {"categories": ["urgent", "support", "billing", "general"]}},
                {"id": "n3", "type": "ai.summarize", "category": "ai", "label": "Summarize Content", "position": {"x": 620, "y": 140}, "config": {"style": "concise", "max_words": 80}},
                {"id": "n4", "type": "action.telegram.send", "category": "action", "label": "Send Notification", "position": {"x": 900, "y": 140}, "config": {"chat_id": "default", "message": "[{{n2.category}}] {{n3.summary}}"}, "approval": {"requires_approval": True, "risk_level": "medium", "description": "Approve sending summarized email alert to Telegram"}},
            ],
            "edges": [
                {"id": "e1", "source": "n1", "target": "n2"},
                {"id": "e2", "source": "n2", "target": "n3"},
                {"id": "e3", "source": "n3", "target": "n4"},
            ],
        },
    },
    "daily_business_report": {
        "name": "Daily Business Report",
        "description": "Scheduled daily report that summarizes business metrics, requests approval, and emails stakeholders.",
        "definition": {
            "schema_version": "1.0",
            "name": "Daily Business Report",
            "description": "Scheduled trigger -> Transform metrics -> Generate report -> Request approval -> Send report.",
            "trigger": {"type": "trigger.schedule", "schedule_kind": "daily", "timezone": "UTC", "config": {"kind": "daily"}},
            "nodes": [
                {"id": "n1", "type": "trigger.schedule", "category": "trigger", "label": "Daily 9AM Schedule", "position": {"x": 80, "y": 140}, "config": {"kind": "daily", "timezone": "UTC"}},
                {"id": "n2", "type": "logic.transform", "category": "logic", "label": "Prepare Business Metrics", "position": {"x": 350, "y": 140}, "config": {"required_fields": []}},
                {"id": "n3", "type": "ai.summarize", "category": "ai", "label": "Generate Executive Report", "position": {"x": 630, "y": 140}, "config": {"style": "executive", "max_words": 150}},
                {"id": "n4", "type": "action.gmail.send", "category": "action", "label": "Email Daily Report", "position": {"x": 910, "y": 140}, "config": {"to": "team@example.com", "subject": "Daily Business Report", "body": "{{n3.summary}}"}, "approval": {"requires_approval": True, "risk_level": "high", "description": "Approve sending daily business report email"}},
            ],
            "edges": [
                {"id": "e1", "source": "n1", "target": "n2"},
                {"id": "e2", "source": "n2", "target": "n3"},
                {"id": "e3", "source": "n3", "target": "n4"},
            ],
        },
    },
}
