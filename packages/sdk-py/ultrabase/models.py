"""Response models for the UltraBase SDK."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Project:
    id: str
    name: str
    slug: str
    org_id: str
    created_at: str


@dataclass
class Source:
    id: str
    project_id: str
    name: str
    type: str
    status: str
    error_message: str | None = None
    metadata: dict = field(default_factory=dict)
    created_at: str = ""


@dataclass
class SearchResult:
    chunk_id: str
    source_id: str
    source_name: str
    content: str
    chunk_index: int
    similarity: float | None
    fused_rank: float


@dataclass
class Agent:
    id: str
    project_id: str
    name: str
    description: str | None = None
    system_prompt: str = ""
    model: str = ""
    tools: list[str] = field(default_factory=list)
    config: dict = field(default_factory=dict)
    created_at: str = ""


@dataclass
class Session:
    id: str
    agent_id: str
    project_id: str
    title: str = ""
    created_at: str = ""


@dataclass
class Workflow:
    id: str
    project_id: str
    name: str
    description: str | None = None
    graph: dict = field(default_factory=dict)
    slug: str | None = None
    is_deployed: bool = False
    created_at: str = ""


@dataclass
class RunResult:
    id: str
    status: str
    input: Any = None
    output: Any = None
    metadata: dict = field(default_factory=dict)
    error_message: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    created_at: str = ""
