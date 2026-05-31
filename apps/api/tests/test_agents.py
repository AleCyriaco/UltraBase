"""Tests for agent endpoints and tools."""

import pytest

from app.agents.tools import BUILTIN_TOOLS, _execute_calculator, get_tools

# =============================================================================
# Tool tests
# =============================================================================


def test_builtin_tools_exist():
    """Built-in tools are registered."""
    assert "knowledge_base_search" in BUILTIN_TOOLS
    assert "calculator" in BUILTIN_TOOLS


def test_get_tools():
    """get_tools returns tool definitions for known tools."""
    tools = get_tools(["knowledge_base_search", "calculator"])
    assert len(tools) == 2
    assert tools[0]["name"] == "knowledge_base_search"
    assert tools[1]["name"] == "calculator"


def test_get_tools_unknown():
    """get_tools skips unknown tools."""
    tools = get_tools(["unknown_tool"])
    assert len(tools) == 0


def test_calculator_basic():
    """Calculator evaluates basic expressions."""
    result = _execute_calculator({"expression": "2 + 3"})
    assert result.output == "5"


def test_calculator_complex():
    """Calculator evaluates complex expressions."""
    result = _execute_calculator({"expression": "sqrt(144) + 2**3"})
    assert result.output == "20.0"


def test_calculator_error():
    """Calculator handles invalid expressions."""
    result = _execute_calculator({"expression": "1 / 0"})
    assert "Error" in result.output


def test_calculator_empty():
    """Calculator handles empty expression."""
    result = _execute_calculator({"expression": ""})
    assert "Error" in result.output


# =============================================================================
# Endpoint tests (auth only)
# =============================================================================


@pytest.mark.asyncio
async def test_list_agents_unauthenticated(client):
    """GET /api/agents without token returns 401."""
    response = await client.get(
        "/api/agents",
        params={"project_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_agent_unauthenticated(client):
    """POST /api/agents without token returns 401."""
    response = await client.post(
        "/api/agents",
        json={
            "project_id": "00000000-0000-0000-0000-000000000000",
            "name": "Test Agent",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_agent_validation(auth_client):
    """POST /api/agents with missing fields returns 422."""
    response = await auth_client.post("/api/agents", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_agent_unauthenticated(client):
    """GET /api/agents/<id> without token returns 401."""
    response = await client.get("/api/agents/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_run_agent_unauthenticated(client):
    """POST /api/agents/<id>/sessions/<sid>/run without token returns 401."""
    response = await client.post(
        "/api/agents/00000000-0000-0000-0000-000000000000/sessions/00000000-0000-0000-0000-000000000000/run",
        json={"message": "hello"},
    )
    assert response.status_code == 401
