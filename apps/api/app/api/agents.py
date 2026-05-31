"""Agent management and runtime API endpoints."""

import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.agents.react import run_agent
from app.core.auth import User, get_current_user
from app.core.database import get_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agents", tags=["agents"])


# =============================================================================
# Request/Response schemas
# =============================================================================


class CreateAgentRequest(BaseModel):
    """Request to create an agent."""

    project_id: str
    name: str
    description: str | None = None
    system_prompt: str = "You are a helpful assistant."
    model: str = "gpt-4o-mini"
    tools: list[str] = []
    config: dict = {}


class UpdateAgentRequest(BaseModel):
    """Request to update an agent."""

    name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    model: str | None = None
    tools: list[str] | None = None
    config: dict | None = None


class CreateSessionRequest(BaseModel):
    """Request to create a session."""

    title: str | None = None


class RunRequest(BaseModel):
    """Request to run an agent."""

    message: str


# =============================================================================
# Agent CRUD
# =============================================================================


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_agent(
    req: CreateAgentRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Create a new agent definition."""
    await _verify_project_access(session, req.project_id, user.id)

    result = await session.execute(
        text(
            """
            INSERT INTO public.agent_definitions
                (project_id, name, description, system_prompt, model, config)
            VALUES (:project_id, :name, :description, :system_prompt, :model, :config)
            RETURNING id, project_id, name, description, system_prompt, model, config, created_at
            """
        ),
        {
            "project_id": req.project_id,
            "name": req.name,
            "description": req.description,
            "system_prompt": req.system_prompt,
            "model": req.model,
            "config": json.dumps({**req.config, "tools": req.tools}),
        },
    )
    row = result.first()
    await session.commit()

    return _agent_response(row)


@router.get("")
async def list_agents(
    project_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all agents for a project."""
    await _verify_project_access(session, project_id, user.id)

    result = await session.execute(
        text(
            """
            SELECT id, project_id, name, description, system_prompt, model, config, created_at
            FROM public.agent_definitions
            WHERE project_id = :project_id
            ORDER BY created_at DESC
            """
        ),
        {"project_id": project_id},
    )
    return [_agent_response(r) for r in result.all()]


@router.get("/{agent_id}")
async def get_agent(
    agent_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get an agent definition."""
    result = await session.execute(
        text(
            """
            SELECT id, project_id, name, description, system_prompt, model, config, created_at
            FROM public.agent_definitions
            WHERE id = :id
            """
        ),
        {"id": str(agent_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(row.project_id), user.id)
    return _agent_response(row)


@router.delete("/{agent_id}")
async def delete_agent(
    agent_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete an agent and its sessions/runs."""
    result = await session.execute(
        text("SELECT project_id FROM public.agent_definitions WHERE id = :id"),
        {"id": str(agent_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    await session.execute(
        text("DELETE FROM public.agent_definitions WHERE id = :id"),
        {"id": str(agent_id)},
    )
    await session.commit()
    return {"deleted": True}


# =============================================================================
# Sessions
# =============================================================================


@router.post("/{agent_id}/sessions", status_code=status.HTTP_201_CREATED)
async def create_session(
    agent_id: UUID,
    req: CreateSessionRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Create a new conversation session for an agent."""
    # Get agent to verify access and get project_id
    result = await session.execute(
        text("SELECT id, project_id FROM public.agent_definitions WHERE id = :id"),
        {"id": str(agent_id)},
    )
    agent = result.first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(agent.project_id), user.id)

    result = await session.execute(
        text(
            """
            INSERT INTO public.agent_sessions (agent_id, project_id, title)
            VALUES (:agent_id, :project_id, :title)
            RETURNING id, agent_id, project_id, title, created_at
            """
        ),
        {
            "agent_id": str(agent_id),
            "project_id": str(agent.project_id),
            "title": req.title or "New conversation",
        },
    )
    row = result.first()
    await session.commit()

    return {
        "id": str(row.id),
        "agent_id": str(row.agent_id),
        "project_id": str(row.project_id),
        "title": row.title,
        "created_at": row.created_at.isoformat(),
    }


@router.get("/{agent_id}/sessions")
async def list_sessions(
    agent_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List sessions for an agent."""
    result = await session.execute(
        text("SELECT project_id FROM public.agent_definitions WHERE id = :id"),
        {"id": str(agent_id)},
    )
    agent = result.first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(agent.project_id), user.id)

    result = await session.execute(
        text(
            """
            SELECT id, agent_id, project_id, title, created_at
            FROM public.agent_sessions
            WHERE agent_id = :agent_id
            ORDER BY created_at DESC
            """
        ),
        {"agent_id": str(agent_id)},
    )
    return [
        {
            "id": str(r.id),
            "agent_id": str(r.agent_id),
            "project_id": str(r.project_id),
            "title": r.title,
            "created_at": r.created_at.isoformat(),
        }
        for r in result.all()
    ]


@router.get("/{agent_id}/sessions/{session_id}/messages")
async def list_messages(
    agent_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List messages in a session."""
    result = await session.execute(
        text("SELECT project_id FROM public.agent_definitions WHERE id = :id"),
        {"id": str(agent_id)},
    )
    agent = result.first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(agent.project_id), user.id)

    result = await session.execute(
        text(
            """
            SELECT id, session_id, role, content, metadata, created_at
            FROM public.agent_messages
            WHERE session_id = :session_id
            ORDER BY created_at ASC
            """
        ),
        {"session_id": str(session_id)},
    )
    return [
        {
            "id": str(r.id),
            "session_id": str(r.session_id),
            "role": r.role,
            "content": r.content,
            "metadata": r.metadata or {},
            "created_at": r.created_at.isoformat(),
        }
        for r in result.all()
    ]


# =============================================================================
# Run (SSE streaming)
# =============================================================================


@router.post("/{agent_id}/sessions/{session_id}/run")
async def run_agent_endpoint(
    agent_id: UUID,
    session_id: UUID,
    req: RunRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Run an agent with a user message. Returns SSE stream."""
    # Get agent definition
    result = await session.execute(
        text(
            """
            SELECT id, project_id, name, system_prompt, model, config
            FROM public.agent_definitions
            WHERE id = :id
            """
        ),
        {"id": str(agent_id)},
    )
    agent = result.first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(agent.project_id), user.id)

    # Verify session exists and belongs to agent
    result = await session.execute(
        text(
            """
            SELECT id FROM public.agent_sessions
            WHERE id = :session_id AND agent_id = :agent_id
            """
        ),
        {"session_id": str(session_id), "agent_id": str(agent_id)},
    )
    if not result.first():
        raise HTTPException(status_code=404, detail="Session not found")

    # Get conversation history
    result = await session.execute(
        text(
            """
            SELECT role, content, metadata
            FROM public.agent_messages
            WHERE session_id = :session_id
            ORDER BY created_at ASC
            """
        ),
        {"session_id": str(session_id)},
    )
    history = []
    for r in result.all():
        if r.role in ("user", "assistant"):
            history.append({"role": r.role, "content": r.content or ""})

    # Parse config for tools
    config = agent.config or {}
    if isinstance(config, str):
        config = json.loads(config)
    tool_names = config.get("tools", [])

    project_id = str(agent.project_id)

    async def event_generator():
        async for event in run_agent(
            session=session,
            agent_id=str(agent.id),
            session_id=str(session_id),
            project_id=project_id,
            user_message=req.message,
            system_prompt=agent.system_prompt,
            model=agent.model,
            tool_names=tool_names,
            history=history,
        ):
            yield {
                "event": event.type,
                "data": json.dumps(event.data),
            }

    return EventSourceResponse(event_generator())


# =============================================================================
# Runs
# =============================================================================


@router.get("/{agent_id}/runs")
async def list_runs(
    agent_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List runs for an agent."""
    result = await session.execute(
        text("SELECT project_id FROM public.agent_definitions WHERE id = :id"),
        {"id": str(agent_id)},
    )
    agent = result.first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await _verify_project_access(session, str(agent.project_id), user.id)

    result = await session.execute(
        text(
            """
            SELECT id, agent_id, session_id, status, error_message,
                   input, output, metadata, started_at, completed_at, created_at
            FROM public.agent_runs
            WHERE agent_id = :agent_id
            ORDER BY created_at DESC
            LIMIT 50
            """
        ),
        {"agent_id": str(agent_id)},
    )
    return [
        {
            "id": str(r.id),
            "agent_id": str(r.agent_id),
            "session_id": str(r.session_id),
            "status": r.status,
            "error_message": r.error_message,
            "input": r.input,
            "output": r.output,
            "metadata": r.metadata or {},
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in result.all()
    ]


@router.get("/runs/{run_id}")
async def get_run(
    run_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a run with its messages."""
    result = await session.execute(
        text(
            """
            SELECT id, agent_id, session_id, project_id, status, error_message,
                   input, output, metadata, started_at, completed_at, created_at
            FROM public.agent_runs
            WHERE id = :id
            """
        ),
        {"id": str(run_id)},
    )
    run = result.first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    await _verify_project_access(session, str(run.project_id), user.id)

    # Get messages for this run's session
    result = await session.execute(
        text(
            """
            SELECT id, role, content, metadata, created_at
            FROM public.agent_messages
            WHERE session_id = :session_id
            ORDER BY created_at ASC
            """
        ),
        {"session_id": str(run.session_id)},
    )
    messages = [
        {
            "id": str(r.id),
            "role": r.role,
            "content": r.content,
            "metadata": r.metadata or {},
            "created_at": r.created_at.isoformat(),
        }
        for r in result.all()
    ]

    return {
        "id": str(run.id),
        "agent_id": str(run.agent_id),
        "session_id": str(run.session_id),
        "project_id": str(run.project_id),
        "status": run.status,
        "error_message": run.error_message,
        "input": run.input,
        "output": run.output,
        "metadata": run.metadata or {},
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat(),
        "messages": messages,
    }


# =============================================================================
# Helpers
# =============================================================================


def _agent_response(row) -> dict:
    """Format an agent definition row."""
    config = row.config or {}
    if isinstance(config, str):
        config = json.loads(config)

    return {
        "id": str(row.id),
        "project_id": str(row.project_id),
        "name": row.name,
        "description": row.description,
        "system_prompt": row.system_prompt,
        "model": row.model,
        "tools": config.get("tools", []),
        "config": config,
        "created_at": row.created_at.isoformat(),
    }


async def _verify_project_access(session: AsyncSession, project_id: str, user_id: UUID):
    """Verify the user has access to the project."""
    result = await session.execute(
        text(
            """
            SELECT 1 FROM public.project_members
            WHERE project_id = :project_id AND user_id = :user_id
            """
        ),
        {"project_id": project_id, "user_id": str(user_id)},
    )
    if not result.first():
        raise HTTPException(status_code=403, detail="Access denied")
