"""Tests for workspace endpoints: create, list."""
import pytest


@pytest.mark.asyncio
async def test_create_workspace(auth_client):
    ac, headers, _ = auth_client
    resp = await ac.post("/api/workspaces", json={"name": "My Workspace"}, headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "My Workspace"
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_list_workspaces(auth_client):
    ac, headers, _ = auth_client
    # Create two workspaces
    await ac.post("/api/workspaces", json={"name": "WS Alpha"}, headers=headers)
    await ac.post("/api/workspaces", json={"name": "WS Beta"}, headers=headers)

    resp = await ac.get("/api/workspaces", headers=headers)
    assert resp.status_code == 200
    workspaces = resp.json()
    assert isinstance(workspaces, list)
    names = [w["name"] for w in workspaces]
    assert "WS Alpha" in names
    assert "WS Beta" in names


@pytest.mark.asyncio
async def test_workspace_isolation_between_users(client):
    """Each user should only see their own workspaces."""
    ac, _ = client

    import uuid
    # User A
    email_a = f"usera_{uuid.uuid4().hex[:6]}@example.com"
    await ac.post("/api/auth/register", json={"email": email_a, "password": "pass", "name": "User A"})
    login_a = await ac.post("/api/auth/login", json={"email": email_a, "password": "pass"})
    headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

    # User B
    email_b = f"userb_{uuid.uuid4().hex[:6]}@example.com"
    await ac.post("/api/auth/register", json={"email": email_b, "password": "pass", "name": "User B"})
    login_b = await ac.post("/api/auth/login", json={"email": email_b, "password": "pass"})
    headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

    await ac.post("/api/workspaces", json={"name": "A's private workspace"}, headers=headers_a)

    resp_b = await ac.get("/api/workspaces", headers=headers_b)
    assert resp_b.status_code == 200, resp_b.text
    names_b = [w["name"] for w in resp_b.json()]
    assert "A's private workspace" not in names_b


@pytest.mark.asyncio
async def test_create_workspace_requires_auth(client):
    ac, _ = client
    resp = await ac.post("/api/workspaces", json={"name": "No auth"})
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_list_workspaces_requires_auth(client):
    ac, _ = client
    resp = await ac.get("/api/workspaces")
    assert resp.status_code in (401, 403)
