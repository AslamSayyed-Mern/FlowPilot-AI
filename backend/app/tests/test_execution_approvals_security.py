import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.scheduler.service import run_due_scheduled_jobs


async def _auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post("/api/auth/register", json={"email": email, "password": "Password123!"})
    login = await client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_invoice_workflow_approval_pause_resume_and_isolation(client: AsyncClient) -> None:
    owner_h = await _auth_headers(client, "exe_owner@example.com")
    other_h = await _auth_headers(client, "exe_other@example.com")

    cloned = await client.post("/api/templates/invoice_processing/clone", headers=owner_h)
    wf_id = cloned.json()["id"]

    # Test run pauses at Google Sheets approval gate
    run_res = await client.post(f"/api/workflows/{wf_id}/test", headers=owner_h, json={})
    assert run_res.status_code == 200
    exe = run_res.json()
    assert exe["status"] == "waiting_approval"
    exe_id = exe["id"]

    approvals = (await client.get("/api/approvals", headers=owner_h)).json()
    assert len(approvals) == 1
    app_id = approvals[0]["id"]
    assert approvals[0]["status"] == "pending"

    # Other user cannot approve
    forbid = await client.post(f"/api/approvals/{app_id}/approve", headers=other_h, json={})
    assert forbid.status_code == 404

    # Owner approves -> resumes and completes
    approved = await client.post(f"/api/approvals/{app_id}/approve", headers=owner_h, json={"note": "Looks good"})
    assert approved.status_code == 200
    assert approved.json()["execution_status"] == "completed"

    # Verify execution detail has completed steps and interpolated Telegram message
    detail = (await client.get(f"/api/executions/{exe_id}", headers=owner_h)).json()
    assert detail["status"] == "completed"
    tg_step = next(s for s in detail["steps"] if s["node_id"] == "n6")
    assert "INV-1042" in tg_step["output_redacted"]["text"]


@pytest.mark.asyncio
async def test_rejected_approval_stops_execution(client: AsyncClient) -> None:
    owner_h = await _auth_headers(client, "rej_owner@example.com")
    cloned = await client.post("/api/templates/email_notification/clone", headers=owner_h)
    wf_id = cloned.json()["id"]

    exe = (await client.post(f"/api/workflows/{wf_id}/test", headers=owner_h, json={})).json()
    assert exe["status"] == "waiting_approval"

    app_id = (await client.get("/api/approvals", headers=owner_h)).json()[0]["id"]
    rej = await client.post(f"/api/approvals/{app_id}/reject", headers=owner_h, json={"note": "Do not send"})
    assert rej.status_code == 200
    assert rej.json()["execution_status"] == "rejected"


@pytest.mark.asyncio
async def test_failure_troubleshoot_and_retry(client: AsyncClient) -> None:
    owner_h = await _auth_headers(client, "fail_owner@example.com")
    # Create workflow where logic.transform requires a missing field
    wf = await client.post(
        "/api/workflows",
        headers=owner_h,
        json={
            "name": "Failing Flow",
            "definition": {
                "schema_version": "1.0",
                "name": "Failing Flow",
                "trigger": {"type": "trigger.manual", "config": {}},
                "nodes": [
                    {"id": "n1", "type": "trigger.manual", "category": "trigger", "label": "Start", "config": {}},
                    {
                        "id": "n2",
                        "type": "logic.transform",
                        "category": "logic",
                        "label": "Strict Validator",
                        "config": {"required_fields": ["non_existent_field"]},
                        "retry": {"max_attempts": 1, "backoff_seconds": 0},
                    },
                ],
                "edges": [{"id": "e1", "source": "n1", "target": "n2"}],
            },
        },
    )
    wf_id = wf.json()["id"]
    exe = (await client.post(f"/api/workflows/{wf_id}/test", headers=owner_h, json={"payload": {"hello": "world"}})).json()
    assert exe["status"] == "failed"

    # AI Troubleshoot
    diag = await client.post(
        "/api/ai/troubleshoot",
        headers=owner_h,
        json={"execution_id": exe["id"], "question": "Why did my workflow fail?"},
    )
    assert diag.status_code == 200
    assert diag.json()["failed_node_id"] == "n2"
    assert diag.json()["safe_to_retry"] is True


@pytest.mark.asyncio
async def test_webhook_hmac_and_scheduler(client: AsyncClient, db_session: AsyncSession) -> None:
    owner_h = await _auth_headers(client, "sched_owner@example.com")

    # Lead management (webhook)
    lead_wf = (await client.post("/api/templates/lead_management/clone", headers=owner_h)).json()
    wf_id = lead_wf["id"]

    payload_bytes = json.dumps({"name": "Bob", "email": "bob@acme.com"}).encode("utf-8")
    bad_wh = await client.post(
        f"/api/webhooks/{wf_id}",
        content=payload_bytes,
        headers={"Content-Type": "application/json", "X-FlowPilot-Signature": "bad"},
    )
    assert bad_wh.status_code == 401

    secret = get_settings().app_secret_key.encode("utf-8")
    good_sig = hmac.new(secret, payload_bytes, hashlib.sha256).hexdigest()
    ok_wh = await client.post(
        f"/api/webhooks/{wf_id}",
        content=payload_bytes,
        headers={"Content-Type": "application/json", "X-FlowPilot-Signature": good_sig},
    )
    assert ok_wh.status_code == 200
    assert ok_wh.json()["status"] == "completed"

    # Daily Business Report (scheduler)
    rep_wf = (await client.post("/api/templates/daily_business_report/clone", headers=owner_h)).json()
    act = await client.post(f"/api/workflows/{rep_wf['id']}/activate", headers=owner_h)
    assert act.status_code == 200
    assert act.json()["status"] == "active"

    ran = await run_due_scheduled_jobs(db_session, now=datetime.now(UTC) + timedelta(days=2))
    assert ran == 1
