import pytest
from httpx import AsyncClient

from app.utils.ssrf import validate_safe_url


async def _auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post("/api/auth/register", json={"email": email, "password": "Password123!"})
    login = await client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_ssrf_blocks_private_addresses() -> None:
    with pytest.raises(ValueError, match="SSRF"):
        validate_safe_url("http://127.0.0.1:8000/secret")
    with pytest.raises(ValueError, match="SSRF"):
        validate_safe_url("http://169.254.169.254/latest/meta-data/")
    assert validate_safe_url("https://api.example.com/webhook") == "https://api.example.com/webhook"


@pytest.mark.asyncio
async def test_oauth_state_mismatch_and_encrypted_connection(client: AsyncClient) -> None:
    headers = await _auth_headers(client, "int_user@example.com")

    # Initiate OAuth2 for gmail
    conn = await client.post("/api/integrations/gmail/connect", headers=headers, json={})
    assert conn.status_code == 200
    body = conn.json()
    assert body["status"] == "oauth_required"
    state = body["state"]

    # Mismatched state rejected
    bad_cb = await client.get(
        "/api/integrations/gmail/callback",
        headers=headers,
        params={"state": "wrong_state", "code": "mock_oauth_code"},
    )
    assert bad_cb.status_code == 400

    # Valid state succeeds
    ok_cb = await client.get(
        "/api/integrations/gmail/callback",
        headers=headers,
        params={"state": state, "code": "mock_oauth_code"},
    )
    assert ok_cb.status_code == 200
    conn_id = ok_cb.json()["id"]

    # Connections list never exposes raw tokens
    listed = await client.get("/api/integrations/connections", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert "credentials_encrypted" not in listed.json()[0]
    assert "access_token" not in listed.json()[0]

    # Test connection
    tested = await client.post(f"/api/integrations/connections/{conn_id}/test", headers=headers)
    assert tested.status_code == 200
    assert tested.json()["ok"] is True

    # Disconnect
    deleted = await client.delete(f"/api/integrations/connections/{conn_id}", headers=headers)
    assert deleted.status_code == 204
