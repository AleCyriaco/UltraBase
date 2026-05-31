"""Tests for workflow endpoints and DAG executor."""

import pytest

from app.workflows.executor import topological_sort

# =============================================================================
# DAG executor tests
# =============================================================================


def test_topological_sort_linear():
    """Linear graph sorts correctly."""
    nodes = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    edges = [
        {"source": "a", "target": "b"},
        {"source": "b", "target": "c"},
    ]
    order = topological_sort(nodes, edges)
    assert order.index("a") < order.index("b") < order.index("c")


def test_topological_sort_parallel():
    """Parallel branches sort correctly."""
    nodes = [{"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "d"}]
    edges = [
        {"source": "a", "target": "b"},
        {"source": "a", "target": "c"},
        {"source": "b", "target": "d"},
        {"source": "c", "target": "d"},
    ]
    order = topological_sort(nodes, edges)
    assert order.index("a") < order.index("b")
    assert order.index("a") < order.index("c")
    assert order.index("b") < order.index("d")
    assert order.index("c") < order.index("d")


def test_topological_sort_single():
    """Single node sorts correctly."""
    nodes = [{"id": "a"}]
    edges = []
    order = topological_sort(nodes, edges)
    assert order == ["a"]


def test_topological_sort_empty():
    """Empty graph returns empty list."""
    order = topological_sort([], [])
    assert order == []


def test_topological_sort_cycle():
    """Cycle raises ValueError."""
    nodes = [{"id": "a"}, {"id": "b"}]
    edges = [
        {"source": "a", "target": "b"},
        {"source": "b", "target": "a"},
    ]
    with pytest.raises(ValueError, match="cycle"):
        topological_sort(nodes, edges)


# =============================================================================
# Endpoint tests (auth only)
# =============================================================================


@pytest.mark.asyncio
async def test_list_workflows_unauthenticated(client):
    """GET /api/workflows without token returns 401."""
    response = await client.get(
        "/api/workflows",
        params={"project_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_workflow_unauthenticated(client):
    """POST /api/workflows without token returns 401."""
    response = await client.post(
        "/api/workflows",
        json={"project_id": "00000000-0000-0000-0000-000000000000", "name": "Test"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_workflow_validation(auth_client):
    """POST /api/workflows with missing fields returns 422."""
    response = await auth_client.post("/api/workflows", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_workflow_unauthenticated(client):
    """GET /api/workflows/<id> without token returns 401."""
    response = await client.get("/api/workflows/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_deploy_workflow_unauthenticated(client):
    """POST /api/workflows/<id>/deploy without token returns 401."""
    response = await client.post("/api/workflows/00000000-0000-0000-0000-000000000000/deploy")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_copilot_unauthenticated(client):
    """POST /api/workflows/copilot without token returns 401."""
    response = await client.post(
        "/api/workflows/copilot",
        json={
            "project_id": "00000000-0000-0000-0000-000000000000",
            "description": "test",
        },
    )
    assert response.status_code == 401
