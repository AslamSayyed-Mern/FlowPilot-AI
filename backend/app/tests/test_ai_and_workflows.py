import pytest
from httpx import AsyncClient


async def _auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post("/api/auth/register", json={"email": email, "password": "Password123!"})
    login = await client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_ai_generate_and_refine_workflow(client: AsyncClient) -> None:
    headers = await _auth_headers(client, "ai_user@example.com")

    gen = await client.post(
        "/api/ai/generate",
        headers=headers,
        json={"instruction": "Whenever I receive an invoice by Gmail, extract vendor and total, add to Google Sheets, notify Telegram."},
    )
    assert gen.status_code == 200
    body = gen.json()
    assert body["validation"]["valid"] is True
    orig_nodes = body["definition"]["nodes"]
    assert len(orig_nodes) >= 4

    # Refine existing workflow
    ref = await client.post(
        "/api/ai/refine",
        headers=headers,
        json={
            "definition": body["definition"],
            "instruction": "Add a condition so that invoices above ₹10,000 require manual approval.",
        },
    )
    assert ref.status_code == 200
    refined_def = ref.json()["definition"]
    assert len(refined_def["nodes"]) == len(orig_nodes) + 1
    assert any(n["type"] == "logic.condition" for n in refined_def["nodes"])
    assert any(n.get("approval", {}).get("requires_approval") is True for n in refined_def["nodes"])


@pytest.mark.asyncio
async def test_workflow_crud_and_owner_isolation(client: AsyncClient) -> None:
    h1 = await _auth_headers(client, "owner1@example.com")
    h2 = await _auth_headers(client, "owner2@example.com")

    # Clone template for owner1
    cloned = await client.post("/api/templates/invoice_processing/clone", headers=h1)
    assert cloned.status_code == 201
    wf_id = cloned.json()["id"]

    # Owner1 can validate & update
    val = await client.post(f"/api/workflows/{wf_id}/validate", headers=h1)
    assert val.status_code == 200
    assert val.json()["valid"] is True

    # Owner2 cannot read, update, or delete Owner1's workflow
    assert (await client.get(f"/api/workflows/{wf_id}", headers=h2)).status_code == 404
    assert (await client.delete(f"/api/workflows/{wf_id}", headers=h2)).status_code == 404

    # Owner1 deletes
    assert (await client.delete(f"/api/workflows/{wf_id}", headers=h1)).status_code == 204
