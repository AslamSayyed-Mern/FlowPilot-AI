import base64
import json
from email.message import EmailMessage
from typing import Any

import httpx

from app.integrations.base import ConnectorAdapter, IntegrationManifest
from app.utils.ssrf import validate_safe_url


class GmailAdapter:
    manifest = IntegrationManifest(
        provider_key="gmail",
        display_name="Gmail",
        auth_type="oauth2",
        description="Read incoming emails/attachments and send automated emails via Google OAuth 2.0.",
        supported_triggers=["trigger.gmail"],
        supported_actions=["action.gmail.extract_attachments", "action.gmail.send"],
    )

    async def test_connection(self, credentials: dict[str, Any]) -> dict[str, Any]:
        if credentials.get("mock") or not credentials.get("access_token"):
            return {"ok": True, "mode": "mock", "account": credentials.get("email", "demo@gmail.com")}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://gmail.googleapis.com/gmail/v1/users/me/profile",
                headers={"Authorization": f"Bearer {credentials['access_token']}"},
            )
            resp.raise_for_status()
            return {"ok": True, "mode": "live", "account": resp.json().get("emailAddress")}

    async def execute_action(
        self,
        action: str,
        config: dict[str, Any],
        context: dict[str, Any],
        credentials: dict[str, Any] | None = None,
        *,
        use_mock: bool = False,
    ) -> dict[str, Any]:
        token = (credentials or {}).get("access_token")
        if action == "action.gmail.extract_attachments":
            trigger_data = context.get("trigger", {})
            if not use_mock and token and not trigger_data.get("attachments") and not trigger_data.get("body"):
                # Fetch latest matching message from Gmail API
                query = config.get("query") or "in:inbox"
                async with httpx.AsyncClient(timeout=15.0) as client:
                    lst = await client.get(
                        "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                        params={"q": query, "maxResults": 1},
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    lst.raise_for_status()
                    msgs = lst.json().get("messages", [])
                    if msgs:
                        msg_res = await client.get(
                            f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{msgs[0]['id']}",
                            params={"format": "full"},
                            headers={"Authorization": f"Bearer {token}"},
                        )
                        msg_res.raise_for_status()
                        snippet = msg_res.json().get("snippet", "")
                        return {
                            "mode": "live",
                            "attachments": [{"filename": "gmail_message", "text": snippet}],
                            "extracted_text": snippet,
                        }

            attachments = trigger_data.get("attachments") or (
                [{"filename": "input_body.txt", "text": str(trigger_data.get("body"))}]
                if trigger_data.get("body")
                else [
                    {
                        "filename": "invoice_acme_1042.pdf",
                        "text": "Vendor: Acme Cloud Pvt Ltd | Invoice No: INV-1042 | Date: 2026-12-15 | Total: 14500",
                    }
                ]
            )
            combined_text = "\n".join(a.get("text", "") for a in attachments)
            return {"attachments": attachments, "extracted_text": combined_text}

        if action == "action.gmail.send":
            to = str(config.get("to", "recipient@example.com"))
            subject = str(config.get("subject", "FlowPilot Notification"))
            body_text = str(config.get("body", ""))
            if use_mock or not token:
                return {"sent": True, "mode": "mock", "message_id": "mock_gmail_msg_1", "to": to, "subject": subject}

            msg = EmailMessage()
            msg["To"] = to
            msg["Subject"] = subject
            msg.set_content(body_text)
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"raw": raw},
                )
                resp.raise_for_status()
                data = resp.json()
                return {"sent": True, "mode": "live", "message_id": data.get("id", ""), "to": to, "subject": subject}

        raise ValueError(f"Unsupported Gmail action: {action}")


class GoogleSheetsAdapter:
    manifest = IntegrationManifest(
        provider_key="google_sheets",
        display_name="Google Sheets",
        auth_type="oauth2",
        description="Append structured rows to Google Sheets spreadsheets.",
        supported_actions=["action.sheets.append_row"],
    )

    async def test_connection(self, credentials: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "mode": "mock" if credentials.get("mock") else "live"}

    async def execute_action(
        self,
        action: str,
        config: dict[str, Any],
        context: dict[str, Any],
        credentials: dict[str, Any] | None = None,
        *,
        use_mock: bool = False,
    ) -> dict[str, Any]:
        spreadsheet_id = config.get("spreadsheet_id", "demo-sheet")
        sheet_name = config.get("sheet_name", "Sheet1")
        if use_mock or not credentials or not credentials.get("access_token"):
            return {
                "mode": "mock",
                "spreadsheet_id": spreadsheet_id,
                "updated_range": f"{sheet_name}!A2:D2",
                "values": config.get("values") or context.get("last_output", {}),
            }
        async with httpx.AsyncClient(timeout=15.0) as client:
            url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{sheet_name}!A1:append"
            resp = await client.post(
                url,
                params={"valueInputOption": "USER_ENTERED"},
                headers={"Authorization": f"Bearer {credentials['access_token']}"},
                json={"values": [list((config.get("values") or {}).values())]},
            )
            resp.raise_for_status()
            return resp.json()


class GoogleDriveAdapter:
    manifest = IntegrationManifest(
        provider_key="google_drive",
        display_name="Google Drive",
        auth_type="oauth2",
        description="Upload documents and generated reports to Google Drive.",
        supported_actions=["action.drive.upload"],
    )

    async def test_connection(self, credentials: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "mode": "mock" if credentials.get("mock") else "live"}

    async def execute_action(
        self,
        action: str,
        config: dict[str, Any],
        context: dict[str, Any],
        credentials: dict[str, Any] | None = None,
        *,
        use_mock: bool = False,
    ) -> dict[str, Any]:
        file_name = str(config.get("file_name", "report.txt"))
        content = str(config.get("content") or json.dumps(context.get("last_output", {}), indent=2))
        token = (credentials or {}).get("access_token")
        if use_mock or not token:
            return {
                "mode": "mock",
                "file_id": f"drive_{file_name}",
                "web_view_link": f"https://drive.google.com/file/d/drive_{file_name}/view",
            }
        metadata: dict[str, Any] = {"name": file_name}
        if config.get("folder_id"):
            metadata["parents"] = [config["folder_id"]]
        boundary = "flowpilot_boundary_7f9a"
        body = (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata)}\r\n"
            f"--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n"
            f"{content}\r\n--{boundary}--"
        ).encode("utf-8")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://www.googleapis.com/upload/drive/v3/files",
                params={"uploadType": "multipart", "fields": "id,webViewLink"},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": f"multipart/related; boundary={boundary}",
                },
                content=body,
            )
            resp.raise_for_status()
            data = resp.json()
            return {"mode": "live", "file_id": data.get("id", ""), "web_view_link": data.get("webViewLink", "")}


class TelegramAdapter:
    manifest = IntegrationManifest(
        provider_key="telegram",
        display_name="Telegram",
        auth_type="api_token",
        description="Send instant workflow notifications and summaries via Telegram Bot API.",
        supported_actions=["action.telegram.send"],
        config_fields=[
            {"key": "bot_token", "label": "Bot Token", "type": "password", "required": True},
            {"key": "default_chat_id", "label": "Default Chat ID", "type": "text", "required": False},
        ],
    )

    async def test_connection(self, credentials: dict[str, Any]) -> dict[str, Any]:
        token = credentials.get("bot_token")
        if credentials.get("mock") or not token:
            return {"ok": True, "mode": "mock", "bot": "FlowPilotMockBot"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"https://api.telegram.org/bot{token}/getMe")
            resp.raise_for_status()
            return {"ok": True, "mode": "live", "bot": resp.json().get("result", {}).get("username")}

    async def execute_action(
        self,
        action: str,
        config: dict[str, Any],
        context: dict[str, Any],
        credentials: dict[str, Any] | None = None,
        *,
        use_mock: bool = False,
    ) -> dict[str, Any]:
        chat_id = config.get("chat_id") or (credentials or {}).get("default_chat_id") or "default"
        message = config.get("message", "FlowPilot notification")
        token = (credentials or {}).get("bot_token")
        if use_mock or not token:
            return {"delivered": True, "mode": "mock", "message_id": "tg_mock_1", "chat_id": chat_id, "text": message}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": message},
            )
            resp.raise_for_status()
            data = resp.json()
            return {"delivered": True, "mode": "live", "message_id": str(data.get("result", {}).get("message_id", ""))}


class WebhookAdapter:
    manifest = IntegrationManifest(
        provider_key="webhook",
        display_name="HTTP Webhook",
        auth_type="webhook",
        description="Receive HMAC-signed inbound webhooks and send SSRF-protected outbound HTTP requests.",
        supported_triggers=["trigger.webhook"],
        supported_actions=["action.http.request"],
        config_fields=[{"key": "signing_secret", "label": "HMAC Signing Secret", "type": "password", "required": False}],
    )

    async def test_connection(self, credentials: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "mode": "ready"}

    async def execute_action(
        self,
        action: str,
        config: dict[str, Any],
        context: dict[str, Any],
        credentials: dict[str, Any] | None = None,
        *,
        use_mock: bool = False,
    ) -> dict[str, Any]:
        url = validate_safe_url(str(config.get("url", "")))
        method = str(config.get("method", "POST")).upper()
        if use_mock:
            return {"status_code": 200, "mode": "mock", "url": url, "method": method, "body": {"ok": True}}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(
                method,
                url,
                headers=config.get("headers") or {},
                json=config.get("body"),
            )
            return {"status_code": resp.status_code, "mode": "live", "body": resp.text[:2000]}


INTEGRATION_ADAPTERS: dict[str, ConnectorAdapter] = {
    "gmail": GmailAdapter(),
    "google_sheets": GoogleSheetsAdapter(),
    "google_drive": GoogleDriveAdapter(),
    "telegram": TelegramAdapter(),
    "webhook": WebhookAdapter(),
}


def get_adapter(provider_key: str) -> ConnectorAdapter | None:
    return INTEGRATION_ADAPTERS.get(provider_key)
