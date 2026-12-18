import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(client: AsyncClient) -> None:
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_login_me_refresh_logout(client: AsyncClient) -> None:
    # Register user
    reg = await client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "StrongPassword123!", "full_name": "Alice"},
    )
    assert reg.status_code == 201
    user_data = reg.json()
    assert user_data["email"] == "alice@example.com"
    assert "hashed_password" not in user_data

    # Duplicate email rejected
    dup = await client.post(
        "/api/auth/register",
        json={"email": "ALICE@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Login
    login = await client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert token
    assert "fp_refresh" in login.cookies

    # /me with token
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # /me without token rejected
    unauth = await client.get("/api/auth/me")
    assert unauth.status_code == 401

    # Refresh token rotation
    ref = await client.post("/api/auth/refresh")
    assert ref.status_code == 200
    assert ref.json()["access_token"]

    # Logout revokes cookie
    out = await client.post("/api/auth/logout")
    assert out.status_code == 200

    # Refresh after logout fails
    ref_after = await client.post("/api/auth/refresh")
    assert ref_after.status_code == 401


@pytest.mark.asyncio
async def test_user_isolation_me(client: AsyncClient) -> None:
    await client.post("/api/auth/register", json={"email": "u1@example.com", "password": "Password123!"})
    await client.post("/api/auth/register", json={"email": "u2@example.com", "password": "Password123!"})

    l1 = await client.post("/api/auth/login", json={"email": "u1@example.com", "password": "Password123!"})
    l2 = await client.post("/api/auth/login", json={"email": "u2@example.com", "password": "Password123!"})

    m1 = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {l1.json()['access_token']}"})
    m2 = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {l2.json()['access_token']}"})

    assert m1.json()["email"] == "u1@example.com"
    assert m2.json()["email"] == "u2@example.com"
    assert m1.json()["id"] != m2.json()["id"]
