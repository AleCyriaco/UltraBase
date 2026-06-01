"""UltraBase async client — wraps all API resources."""

import json
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import httpx

from ultrabase.models import (
    Agent,
    Project,
    RunResult,
    SearchResult,
    Session,
    Source,
    Workflow,
)


class UltraBase:
    """Async client for the UltraBase API.

    Usage:
        async with UltraBase("http://localhost:8001", token="jwt...") as ub:
            projects = await ub.projects.list()
    """

    def __init__(self, base_url: str, token: str, timeout: float = 30):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self.timeout,
        )
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()

    @property
    def _c(self) -> httpx.AsyncClient:
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context manager.")
        return self._client

    # =========================================================================
    # Auth
    # =========================================================================

    async def get_me(self) -> dict:
        """Get the current authenticated user."""
        r = await self._c.get("/api/auth/me")
        r.raise_for_status()
        return r.json()

    # =========================================================================
    # Projects
    # =========================================================================

    class ProjectsAPI:
        def __init__(self, client: "UltraBase"):
            self._c = client._c

        async def create(
            self,
            org_name: str,
            org_slug: str,
            project_name: str,
            project_slug: str,
        ) -> Project:
            """Create a new project."""
            r = await self._c.post(
                "/api/projects",
                json={
                    "org_name": org_name,
                    "org_slug": org_slug,
                    "project_name": project_name,
                    "project_slug": project_slug,
                },
            )
            r.raise_for_status()
            return Project(**r.json())

        async def list(self) -> list[Project]:
            """List all projects."""
            r = await self._c.get("/api/projects")
            r.raise_for_status()
            return [Project(**p) for p in r.json()]

        async def get(self, project_id: str) -> Project:
            """Get a project by ID."""
            r = await self._c.get(f"/api/projects/{project_id}")
            r.raise_for_status()
            return Project(**r.json())

    @property
    def projects(self) -> "UltraBase.ProjectsAPI":
        return self.ProjectsAPI(self)

    # =========================================================================
    # RAG
    # =========================================================================

    class RAGAPI:
        def __init__(self, client: "UltraBase"):
            self._c = client._c

        async def create_source(
            self, project_id: str, name: str, content: str, type: str = "text"
        ) -> dict:
            """Create a source from text or URL."""
            r = await self._c.post(
                "/api/rag/sources",
                json={
                    "project_id": project_id,
                    "name": name,
                    "content": content,
                    "type": type,
                },
            )
            r.raise_for_status()
            return r.json()

        async def upload_source(
            self, project_id: str, file_path: str
        ) -> dict:
            """Upload a file as a RAG source."""
            path = Path(file_path)
            with open(path, "rb") as f:
                r = await self._c.post(
                    "/api/rag/sources/upload",
                    params={"project_id": project_id},
                    files={"file": (path.name, f)},
                )
            r.raise_for_status()
            return r.json()

        async def list_sources(self, project_id: str) -> list[Source]:
            """List all sources for a project."""
            r = await self._c.get(
                "/api/rag/sources", params={"project_id": project_id}
            )
            r.raise_for_status()
            return [Source(**s) for s in r.json()]

        async def get_source(self, source_id: str) -> dict:
            """Get source detail with extracted text."""
            r = await self._c.get(f"/api/rag/sources/{source_id}")
            r.raise_for_status()
            return r.json()

        async def delete_source(self, source_id: str) -> bool:
            """Delete a source and its chunks."""
            r = await self._c.delete(f"/api/rag/sources/{source_id}")
            r.raise_for_status()
            return r.json().get("deleted", True)

        async def search(
            self, project_id: str, query: str, limit: int = 10
        ) -> list[SearchResult]:
            """Hybrid search across a project's knowledge base."""
            r = await self._c.post(
                "/api/rag/search",
                json={"project_id": project_id, "query": query, "limit": limit},
            )
            r.raise_for_status()
            return [SearchResult(**s) for s in r.json()]

    @property
    def rag(self) -> "UltraBase.RAGAPI":
        return self.RAGAPI(self)

    # =========================================================================
    # Agents
    # =========================================================================

    class AgentsAPI:
        def __init__(self, client: "UltraBase"):
            self._c = client._c

        async def create(
            self,
            project_id: str,
            name: str,
            system_prompt: str = "You are a helpful assistant.",
            model: str = "gpt-4o-mini",
            tools: list[str] | None = None,
            description: str | None = None,
        ) -> Agent:
            """Create a new agent."""
            r = await self._c.post(
                "/api/agents",
                json={
                    "project_id": project_id,
                    "name": name,
                    "system_prompt": system_prompt,
                    "model": model,
                    "tools": tools or [],
                    "description": description,
                },
            )
            r.raise_for_status()
            return Agent(**r.json())

        async def list(self, project_id: str) -> list[Agent]:
            """List all agents for a project."""
            r = await self._c.get(
                "/api/agents", params={"project_id": project_id}
            )
            r.raise_for_status()
            return [Agent(**a) for a in r.json()]

        async def get(self, agent_id: str) -> Agent:
            """Get an agent by ID."""
            r = await self._c.get(f"/api/agents/{agent_id}")
            r.raise_for_status()
            return Agent(**r.json())

        async def delete(self, agent_id: str) -> bool:
            """Delete an agent."""
            r = await self._c.delete(f"/api/agents/{agent_id}")
            r.raise_for_status()
            return r.json().get("deleted", True)

        async def create_session(
            self, agent_id: str, title: str | None = None
        ) -> Session:
            """Create a new conversation session."""
            r = await self._c.post(
                f"/api/agents/{agent_id}/sessions",
                json={"title": title},
            )
            r.raise_for_status()
            return Session(**r.json())

        async def list_sessions(self, agent_id: str) -> list[Session]:
            """List sessions for an agent."""
            r = await self._c.get(f"/api/agents/{agent_id}/sessions")
            r.raise_for_status()
            return [Session(**s) for s in r.json()]

        async def list_messages(self, agent_id: str, session_id: str) -> list[dict]:
            """List messages in a session."""
            r = await self._c.get(
                f"/api/agents/{agent_id}/sessions/{session_id}/messages"
            )
            r.raise_for_status()
            return r.json()

        async def run(
            self, agent_id: str, session_id: str, message: str
        ) -> AsyncGenerator[dict, None]:
            """Run an agent and stream SSE events."""
            async with self._c.stream(
                "POST",
                f"/api/agents/{agent_id}/sessions/{session_id}/run",
                json={"message": message},
            ) as r:
                r.raise_for_status()
                async for line in r.aiter_lines():
                    if line.startswith("data: "):
                        yield json.loads(line[6:])

        async def list_runs(self, agent_id: str) -> list[RunResult]:
            """List runs for an agent."""
            r = await self._c.get(f"/api/agents/{agent_id}/runs")
            r.raise_for_status()
            return [RunResult(**run) for run in r.json()]

        async def get_run(self, run_id: str) -> dict:
            """Get a run with messages."""
            r = await self._c.get(f"/api/agents/runs/{run_id}")
            r.raise_for_status()
            return r.json()

    @property
    def agents(self) -> "UltraBase.AgentsAPI":
        return self.AgentsAPI(self)

    # =========================================================================
    # Workflows
    # =========================================================================

    class WorkflowsAPI:
        def __init__(self, client: "UltraBase"):
            self._c = client._c

        async def create(
            self,
            project_id: str,
            name: str,
            graph: dict | None = None,
            description: str | None = None,
        ) -> Workflow:
            """Create a new workflow."""
            r = await self._c.post(
                "/api/workflows",
                json={
                    "project_id": project_id,
                    "name": name,
                    "graph": graph or {"nodes": [], "edges": []},
                    "description": description,
                },
            )
            r.raise_for_status()
            return Workflow(**r.json())

        async def list(self, project_id: str) -> list[Workflow]:
            """List all workflows for a project."""
            r = await self._c.get(
                "/api/workflows", params={"project_id": project_id}
            )
            r.raise_for_status()
            return [Workflow(**w) for w in r.json()]

        async def get(self, workflow_id: str) -> Workflow:
            """Get a workflow by ID."""
            r = await self._c.get(f"/api/workflows/{workflow_id}")
            r.raise_for_status()
            return Workflow(**r.json())

        async def update(
            self,
            workflow_id: str,
            name: str | None = None,
            graph: dict | None = None,
            description: str | None = None,
        ) -> Workflow:
            """Update a workflow."""
            body: dict = {}
            if name is not None:
                body["name"] = name
            if graph is not None:
                body["graph"] = graph
            if description is not None:
                body["description"] = description
            r = await self._c.put(f"/api/workflows/{workflow_id}", json=body)
            r.raise_for_status()
            return Workflow(**r.json())

        async def delete(self, workflow_id: str) -> bool:
            """Delete a workflow."""
            r = await self._c.delete(f"/api/workflows/{workflow_id}")
            r.raise_for_status()
            return r.json().get("deleted", True)

        async def deploy(self, workflow_id: str) -> dict:
            """Deploy a workflow as an HTTP endpoint."""
            r = await self._c.post(f"/api/workflows/{workflow_id}/deploy")
            r.raise_for_status()
            return r.json()

        async def run(
            self, workflow_id: str, input_data: dict | None = None
        ) -> AsyncGenerator[dict, None]:
            """Run a workflow and stream SSE events."""
            async with self._c.stream(
                "POST",
                f"/api/workflows/{workflow_id}/run",
                json={"input": input_data or {}},
            ) as r:
                r.raise_for_status()
                async for line in r.aiter_lines():
                    if line.startswith("data: "):
                        yield json.loads(line[6:])

        async def copilot(self, project_id: str, description: str) -> dict:
            """Generate a workflow graph from natural language."""
            r = await self._c.post(
                "/api/workflows/copilot",
                json={"project_id": project_id, "description": description},
            )
            r.raise_for_status()
            return r.json()

    @property
    def workflows(self) -> "UltraBase.WorkflowsAPI":
        return self.WorkflowsAPI(self)

    # =========================================================================
    # Storage
    # =========================================================================

    class StorageAPI:
        def __init__(self, client: "UltraBase"):
            self._c = client._c

        async def upload(
            self, file_path: str, bucket: str = "default"
        ) -> dict:
            """Upload a file to storage."""
            path = Path(file_path)
            with open(path, "rb") as f:
                r = await self._c.post(
                    "/api/storage/upload",
                    params={"bucket": bucket},
                    files={"file": (path.name, f)},
                )
            r.raise_for_status()
            return r.json()

        async def list_buckets(self) -> list[dict]:
            """List all storage buckets."""
            r = await self._c.get("/api/storage/buckets")
            r.raise_for_status()
            return r.json()

        async def list_objects(self, bucket: str) -> list[dict]:
            """List objects in a bucket."""
            r = await self._c.get(f"/api/storage/objects/{bucket}")
            r.raise_for_status()
            return r.json()

    @property
    def storage(self) -> "UltraBase.StorageAPI":
        return self.StorageAPI(self)
