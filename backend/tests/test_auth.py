"""Tests for authentication endpoints: register, login, /me."""
import pytest
import uuid


@pytest.mark.asyncio
async def test_register_success(client):
    ac, _ = client
    email = f"new_{uuid.uuid4().hex[:8]}@example.com"
    resp = await ac.post("/api/auth/register", json={
        "email": email,
        "password": "securepass",
        "name": "Alice",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == email
    assert data["name"] == "Alice"
    assert "id" in data
    # Password must never be returned
    assert "password" not in data
    assert "hashed_password" not in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    ac, _ = client
    email = f"dup_{uuid.uuid4().hex[:8]}@example.com"
    payload = {"email": email, "password": "pass", "name": "Bob"}
    await ac.post("/api/auth/register", json=payload)
    resp = await ac.post("/api/auth/register", json=payload)
    assert resp.status_code == 400
    assert "already registered" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_success(client):
    ac, _ = client
    email = f"login_{uuid.uuid4().hex[:8]}@example.com"
    await ac.post("/api/auth/register", json={"email": email, "password": "mypassword", "name": "Carol"})

    resp = await ac.post("/api/auth/login", json={"email": email, "password": "mypassword"})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    ac, _ = client
    email = f"wp_{uuid.uuid4().hex[:8]}@example.com"
    await ac.post("/api/auth/register", json={"email": email, "password": "correct", "name": "Dave"})

    resp = await ac.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert resp.status_code == 401
    assert "invalid" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    ac, _ = client
    resp = await ac.post("/api/auth/login", json={"email": "nobody@example.com", "password": "pass"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_authenticated(auth_client):
    ac, headers, _ = auth_client
    resp = await ac.get("/api/auth/me", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "id" in data
    assert "@" in data["email"]


@pytest.mark.asyncio
async def test_me_unauthenticated(client):
    ac, _ = client
    resp = await ac.get("/api/auth/me")
    # HTTPBearer returns 403 when Authorization header is missing
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_me_invalid_token(client):
    ac, _ = client
    resp = await ac.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_health(client):
    ac, _ = client
    resp = await ac.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
