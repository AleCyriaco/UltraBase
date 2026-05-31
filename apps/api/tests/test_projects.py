"""Tests for project endpoints.

These tests run against the FastAPI app without a real database,
so they test auth/validation but not actual DB operations.
"""

import pytest


@pytest.mark.asyncio
async def test_list_projects_unauthenticated(client):
    """GET /api/projects without token returns 401."""
    response = await client.get("/api/projects")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_project_unauthenticated(client):
    """POST /api/projects without token returns 401."""
    response = await client.post(
        "/api/projects",
        json={
            "org_name": "Test Org",
            "org_slug": "test-org",
            "project_name": "Test Project",
            "project_slug": "test-project",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_project_validation(auth_client):
    """POST /api/projects with missing fields returns 422."""
    response = await auth_client.post("/api/projects", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_project_unauthenticated(client):
    """GET /api/projects/<id> without token returns 401."""
    response = await client.get("/api/projects/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 401
