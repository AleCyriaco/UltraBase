"""Tests for auth endpoints."""

import pytest


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client):
    """GET /api/auth/me without token returns 401."""
    response = await client.get("/api/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me_authenticated(auth_client, mock_user_id):
    """GET /api/auth/me with valid token returns user info."""
    response = await auth_client.get("/api/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == mock_user_id
    assert data["role"] == "authenticated"
    assert data["email"] == "test@example.com"
