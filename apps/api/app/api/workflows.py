"""Workflow management and execution API endpoints."""

import json
import logging
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.agents.llm import chat_completion
from app.core.auth import User, get_current_user
from app.core.database import get_session
from app.workflows.executor import execute_workflow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflows", tags=["workflows"])


# =============================================================================
# Request/Response schemas
# =============================================================================


class CreateWorkflowRequest(BaseModel):
    """Request to create a workflow."""

    project_id: str
    name: str
    description: str | None = None
    graph: dict = {"nodes": [], "edges": []}


class UpdateWorkflowRequest(BaseModel):
    """Request to update a workflow."""

    name: str | None = None
    description: str | None = None
    graph: dict | None = None


class RunWorkflowRequest(BaseModel):
    """Request to run a workflow."""

    input: dict = {}


class CopilotRequest(BaseModel):
    """Request to generate a workflow from NL description."""

    project_id: str
    description: str


# =============================================================================
# CRUD
# =============================================================================


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_workflow(
    req: CreateWorkflowRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Create a new workflow definition."""
    await _verify_project_access(session, req.project_id, user.id)

    result = await session.execute(
        text(
            """INSERT INTO public.workflow_definitions
            (project_id, name, description, graph)
            VALUES (:project_id, :name, :description, :graph)
            RETURNING id, project_id, name, description, graph, slug,
                      is_deployed, created_at"""
        ),
        {
            "project_id": req.project_id,
            "name": req.name,
            "description": req.description,
            "graph": json.dumps(req.graph),
        },
    )
    row = result.first()
    await session.commit()
    return _workflow_response(row)


@router.get("")
async def list_workflows(
    project_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all workflows for a project."""
    await _verify_project_access(session, project_id, user.id)

    result = await session.execute(
        text(
            """SELECT id, project_id, name, description, graph, slug,
                      is_deployed, created_at
            FROM public.workflow_definitions
            WHERE project_id = :project_id
            ORDER BY created_at DESC"""
        ),
        {"project_id": project_id},
    )
    return [_workflow_response(r) for r in result.all()]


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a workflow definition."""
    result = await session.execute(
        text(
            """SELECT id, project_id, name, description, graph, slug,
                      is_deployed, created_at
            FROM public.workflow_definitions WHERE id = :id"""
        ),
        {"id": str(workflow_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await _verify_project_access(session, str(row.project_id), user.id)
    return _workflow_response(row)


@router.put("/{workflow_id}")
async def update_workflow(
    workflow_id: UUID,
    req: UpdateWorkflowRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Update a workflow definition."""
    result = await session.execute(
        text("SELECT project_id FROM public.workflow_definitions WHERE id = :id"),
        {"id": str(workflow_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    updates = {}
    if req.name is not None:
        updates["name"] = req.name
    if req.description is not None:
        updates["description"] = req.description
    if req.graph is not None:
        updates["graph"] = json.dumps(req.graph)

    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    set_clause = ", ".join(f"{k} = :{k}" for k in updates)
    await session.execute(
        text(f"UPDATE public.workflow_definitions SET {set_clause} WHERE id = :id"),
        {**updates, "id": str(workflow_id)},
    )
    await session.commit()

    result = await session.execute(
        text(
            """SELECT id, project_id, name, description, graph, slug,
                      is_deployed, created_at
            FROM public.workflow_definitions WHERE id = :id"""
        ),
        {"id": str(workflow_id)},
    )
    return _workflow_response(result.first())


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete a workflow."""
    result = await session.execute(
        text("SELECT project_id FROM public.workflow_definitions WHERE id = :id"),
        {"id": str(workflow_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    await session.execute(
        text("DELETE FROM public.workflow_definitions WHERE id = :id"),
        {"id": str(workflow_id)},
    )
    await session.commit()
    return {"deleted": True}


# =============================================================================
# Run (SSE)
# =============================================================================


@router.post("/{workflow_id}/run")
async def run_workflow(
    workflow_id: UUID,
    req: RunWorkflowRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Execute a workflow. Returns SSE stream of execution events."""
    result = await session.execute(
        text(
            """SELECT id, project_id, graph
            FROM public.workflow_definitions WHERE id = :id"""
        ),
        {"id": str(workflow_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    graph = row.graph
    if isinstance(graph, str):
        graph = json.loads(graph)

    project_id = str(row.project_id)
    wf_id = str(row.id)

    async def event_generator():
        async for event in execute_workflow(
            session=session,
            workflow_id=wf_id,
            project_id=project_id,
            graph=graph,
            input_data=req.input,
        ):
            yield {
                "event": event.type,
                "data": json.dumps(event.data),
            }

    return EventSourceResponse(event_generator())


# =============================================================================
# Deploy
# =============================================================================


@router.post("/{workflow_id}/deploy")
async def deploy_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Deploy a workflow as a callable HTTP endpoint."""
    result = await session.execute(
        text(
            """SELECT id, project_id, name, slug, is_deployed
            FROM public.workflow_definitions WHERE id = :id"""
        ),
        {"id": str(workflow_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    # Generate slug from name if not set
    slug = row.slug
    if not slug:
        slug = re.sub(r"[^a-z0-9]+", "-", row.name.lower()).strip("-")
        # Check for uniqueness
        existing = await session.execute(
            text(
                """SELECT id FROM public.workflow_definitions
                WHERE slug = :slug AND project_id = :pid AND id != :id"""
            ),
            {"slug": slug, "pid": str(row.project_id), "id": str(row.id)},
        )
        if existing.first():
            slug = f"{slug}-{str(row.id)[:8]}"

    await session.execute(
        text(
            """UPDATE public.workflow_definitions
            SET slug = :slug, is_deployed = true WHERE id = :id"""
        ),
        {"id": str(workflow_id), "slug": slug},
    )
    await session.commit()

    return {
        "deployed": True,
        "slug": slug,
        "url": f"/api/workflows/deployed/{slug}",
    }


# =============================================================================
# Deployed endpoint (public, no auth — uses slug)
# =============================================================================


@router.post("/deployed/{slug}")
async def call_deployed_workflow(
    slug: str,
    body: dict | None = None,
    session: AsyncSession = Depends(get_session),
):
    """Call a deployed workflow by its slug. No auth required."""
    result = await session.execute(
        text(
            """SELECT id, project_id, graph, is_deployed
            FROM public.workflow_definitions WHERE slug = :slug AND is_deployed = true"""
        ),
        {"slug": slug},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Deployed workflow not found")

    graph = row.graph
    if isinstance(graph, str):
        graph = json.loads(graph)

    # Execute synchronously and return final output
    final_output = {}
    async for event in execute_workflow(
        session=session,
        workflow_id=str(row.id),
        project_id=str(row.project_id),
        graph=graph,
        input_data=body or {},
    ):
        if event.type == "workflow_complete":
            final_output = event.data.get("output", {})
        elif event.type == "workflow_error":
            raise HTTPException(status_code=500, detail=event.data.get("error", "Execution failed"))

    return final_output


# =============================================================================
# Runs
# =============================================================================


@router.get("/{workflow_id}/runs")
async def list_workflow_runs(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List runs for a workflow."""
    result = await session.execute(
        text("SELECT project_id FROM public.workflow_definitions WHERE id = :id"),
        {"id": str(workflow_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    result = await session.execute(
        text(
            """SELECT id, workflow_id, status, input, output, metadata,
                      started_at, completed_at, created_at
            FROM public.workflow_runs
            WHERE workflow_id = :workflow_id
            ORDER BY created_at DESC LIMIT 50"""
        ),
        {"workflow_id": str(workflow_id)},
    )
    return [
        {
            "id": str(r.id),
            "workflow_id": str(r.workflow_id),
            "status": r.status,
            "input": r.input or {},
            "output": r.output or {},
            "metadata": r.metadata or {},
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in result.all()
    ]


@router.get("/runs/{run_id}")
async def get_workflow_run(
    run_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a workflow run with node-level execution details."""
    result = await session.execute(
        text(
            """SELECT id, workflow_id, project_id, status, error_message,
                      input, output, metadata, started_at, completed_at, created_at
            FROM public.workflow_runs WHERE id = :id"""
        ),
        {"id": str(run_id)},
    )
    run = result.first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    await _verify_project_access(session, str(run.project_id), user.id)

    # Get node runs
    result = await session.execute(
        text(
            """SELECT id, node_id, status, error_message, input, output,
                      metadata, started_at, completed_at
            FROM public.workflow_node_runs
            WHERE run_id = :run_id
            ORDER BY created_at ASC"""
        ),
        {"run_id": str(run_id)},
    )
    node_runs = [
        {
            "id": str(r.id),
            "node_id": r.node_id,
            "status": r.status,
            "error_message": r.error_message,
            "input": r.input or {},
            "output": r.output or {},
            "metadata": r.metadata or {},
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in result.all()
    ]

    return {
        "id": str(run.id),
        "workflow_id": str(run.workflow_id),
        "project_id": str(run.project_id),
        "status": run.status,
        "error_message": run.error_message,
        "input": run.input or {},
        "output": run.output or {},
        "metadata": run.metadata or {},
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat(),
        "node_runs": node_runs,
    }


# =============================================================================
# NL Copilot
# =============================================================================


@router.post("/copilot")
async def copilot_generate(
    req: CopilotRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Generate a workflow graph from a natural language description."""
    await _verify_project_access(session, req.project_id, user.id)

    # Get available agents for context
    result = await session.execute(
        text(
            """SELECT id, name FROM public.agent_definitions
            WHERE project_id = :project_id"""
        ),
        {"project_id": req.project_id},
    )
    agents = [{"id": str(r.id), "name": r.name} for r in result.all()]

    agent_context = ""
    if agents:
        agent_list = ", ".join(f"{a['name']} (id: {a['id']})" for a in agents)
        agent_context = f"\nAvailable agents: {agent_list}"

    system_prompt = f"""You are a workflow graph generator. Given a description,
generate a valid workflow graph JSON with 'nodes' and 'edges' arrays.

Node types:
- trigger: Entry point. data.config: {{}}
- condition: Conditional branch. data.config: {{condition: "Python expression"}}
- agent: Run an AI agent. data.config: {{agent_id: "uuid", message: "template"}}
- http: Make HTTP request. data.config: {{method: "GET/POST", url: "...", body: "..."}}
- code: Run Python code. data.config: {{code: "output = {{...}}"}}

Each node: {{"id": "node_1", "type": "trigger", "position": {{"x": 100, "y": 100}},
           "data": {{"label": "Name", "config": {{}}}}}}
Each edge: {{id: "e1", source: "node_1", target: "node_2"}}
{agent_context}

Return ONLY valid JSON, no explanation."""

    response = await chat_completion(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": req.description},
        ],
        temperature=0.3,
    )

    # Parse the response
    content = response.message.content or ""
    # Extract JSON from the response
    try:
        # Try to find JSON in the response
        json_match = re.search(r"\{[\s\S]*\}", content)
        if json_match:
            graph = json.loads(json_match.group())
        else:
            graph = json.loads(content)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail="Failed to generate valid workflow graph. Please try again.",
        )

    # Validate structure
    if "nodes" not in graph or "edges" not in graph:
        raise HTTPException(
            status_code=500,
            detail="Generated graph missing nodes or edges. Please try again.",
        )

    return {"graph": graph}


# =============================================================================
# Helpers
# =============================================================================


def _workflow_response(row) -> dict:
    """Format a workflow definition row."""
    graph = row.graph or {}
    if isinstance(graph, str):
        graph = json.loads(graph)

    return {
        "id": str(row.id),
        "project_id": str(row.project_id),
        "name": row.name,
        "description": row.description,
        "graph": graph,
        "slug": row.slug,
        "is_deployed": row.is_deployed,
        "created_at": row.created_at.isoformat(),
    }


async def _verify_project_access(session: AsyncSession, project_id: str, user_id: UUID):
    """Verify the user has access to the project."""
    result = await session.execute(
        text(
            """SELECT 1 FROM public.project_members
            WHERE project_id = :project_id AND user_id = :user_id"""
        ),
        {"project_id": project_id, "user_id": str(user_id)},
    )
    if not result.first():
        raise HTTPException(status_code=403, detail="Access denied")
