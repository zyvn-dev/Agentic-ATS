"""Integration tests for the FastAPI API."""

import pytest
from httpx import AsyncClient, ASGITransport

from ats.api.app import create_app
from ats.database import engine, init_db
from ats.models.db import Base


@pytest.fixture
async def app():
    test_app = create_app()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_app
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def auth_client(client):
    await client.post("/api/v1/auth/register", json={
        "email": "test@test.com",
        "password": "testpass123",
        "full_name": "Test User",
        "role": "admin",
    })
    resp = await client.post("/api/v1/auth/login", data={
        "username": "test@test.com",
        "password": "testpass123",
    })
    token = resp.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_register_and_login(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "new@test.com",
        "password": "newpass123",
        "full_name": "New User",
        "role": "recruiter",
    })
    assert resp.status_code == 201

    resp = await client.post("/api/v1/auth/login", data={
        "username": "new@test.com",
        "password": "newpass123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_create_job(auth_client):
    resp = await auth_client.post("/api/v1/jobs/", json={
        "title": "Test Job",
        "department": "Engineering",
        "description": "A test job posting",
        "requirements": ["Python", "SQL"],
        "must_haves": ["Python"],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Test Job"
    assert data["id"]


@pytest.mark.asyncio
async def test_list_jobs(auth_client):
    await auth_client.post("/api/v1/jobs/", json={
        "title": "Job 1",
        "description": "Description 1",
    })
    resp = await auth_client.get("/api/v1/jobs/")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_model_registry(client):
    resp = await client.get("/api/v1/models/")
    assert resp.status_code == 200
    data = resp.json()
    assert "models" in data
    assert len(data["models"]) >= 5

    model_ids = [m["id"] for m in data["models"]]
    assert "bm25-custom" in model_ids
    assert "text-embedding-3-small" in model_ids


@pytest.mark.asyncio
async def test_unauthorized_access(client):
    resp = await client.get("/api/v1/jobs/")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_approval_workflow(auth_client):
    job_resp = await auth_client.post("/api/v1/jobs/", json={
        "title": "Approval Test Job",
        "description": "Testing approvals",
    })
    job_id = job_resp.json()["id"]

    resp = await auth_client.get("/api/v1/approvals/pending")
    assert resp.status_code == 200
