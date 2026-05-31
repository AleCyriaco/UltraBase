"""Tests for health and root endpoints."""

import pytest


@pytest.mark.asyncio
async def test_root(client):
    """GET / returns welcome message."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "UltraBase API"
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_health(client):
    """GET /health returns ok status."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "timestamp" in data
