/**
 * UltraBase TypeScript SDK — client for the UltraBase API.
 *
 * Usage:
 *   const ub = new UltraBase("http://localhost:8001", "jwt-token");
 *   const projects = await ub.projects.list();
 */

// =============================================================================
// Types
// =============================================================================

export interface Project {
  id: string;
  name: string;
  slug: string;
  org_id: string;
  created_at: string;
}

export interface Source {
  id: string;
  project_id: string;
  name: string;
  type: string;
  status: string;
  error_message?: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface SearchResult {
  chunk_id: string;
  source_id: string;
  source_name: string;
  content: string;
  chunk_index: number;
  similarity: number | null;
  fused_rank: number;
}

export interface Agent {
  id: string;
  project_id: string;
  name: string;
  description?: string;
  system_prompt: string;
  model: string;
  tools: string[];
  config?: Record<string, unknown>;
  created_at: string;
}

export interface Session {
  id: string;
  agent_id: string;
  project_id: string;
  title: string;
  created_at: string;
}

export interface Workflow {
  id: string;
  project_id: string;
  name: string;
  description?: string;
  graph: { nodes: unknown[]; edges: unknown[] };
  slug?: string;
  is_deployed: boolean;
  created_at: string;
}

export interface RunResult {
  id: string;
  status: string;
  input?: unknown;
  output?: unknown;
  metadata?: Record<string, unknown>;
  error_message?: string;
  started_at?: string;
  completed_at?: string;
  created_at: string;
}

// =============================================================================
// Client
// =============================================================================

export class UltraBase {
  private baseUrl: string;
  private token: string;
  private timeout: number;

  public projects: ProjectsAPI;
  public rag: RAGAPI;
  public agents: AgentsAPI;
  public workflows: WorkflowsAPI;
  public storage: StorageAPI;

  constructor(baseUrl: string, token: string, timeout = 30000) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.token = token;
    this.timeout = timeout;

    this.projects = new ProjectsAPI(this);
    this.rag = new RAGAPI(this);
    this.agents = new AgentsAPI(this);
    this.workflows = new WorkflowsAPI(this);
    this.storage = new StorageAPI(this);
  }

  /** Make an authenticated HTTP request. */
  async request<T>(
    method: string,
    path: string,
    body?: unknown,
    params?: Record<string, string>
  ): Promise<T> {
    const url = new URL(path, this.baseUrl);
    if (params) {
      for (const [k, v] of Object.entries(params)) {
        url.searchParams.set(k, v);
      }
    }

    const res = await fetch(url.toString(), {
      method,
      headers: {
        Authorization: `Bearer ${this.token}`,
        "Content-Type": "application/json",
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(this.timeout),
    });

    if (!res.ok) {
      const text = await res.text();
      throw new Error(`UltraBase API error ${res.status}: ${text}`);
    }

    return res.json() as Promise<T>;
  }

  /** Stream SSE events from a POST endpoint. */
  async *stream(
    path: string,
    body?: unknown
  ): AsyncGenerator<Record<string, unknown>> {
    const url = new URL(path, this.baseUrl);
    const res = await fetch(url.toString(), {
      method: "POST",
      headers: {
        Authorization: `Bearer ${this.token}`,
        "Content-Type": "application/json",
      },
      body: body ? JSON.stringify(body) : undefined,
    });

    if (!res.ok) {
      const text = await res.text();
      throw new Error(`UltraBase API error ${res.status}: ${text}`);
    }

    const reader = res.body?.getReader();
    const decoder = new TextDecoder();
    if (!reader) return;

    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (line.startsWith("data: ")) {
          try {
            yield JSON.parse(line.slice(6));
          } catch {
            // ignore parse errors
          }
        }
      }
    }
  }

  /** Get the current authenticated user. */
  async getMe(): Promise<{ id: string; role: string; email: string }> {
    return this.request("GET", "/api/auth/me");
  }
}

// =============================================================================
// Resource APIs
// =============================================================================

class ProjectsAPI {
  constructor(private ub: UltraBase) {}

  async create(
    orgName: string,
    orgSlug: string,
    projectName: string,
    projectSlug: string
  ): Promise<Project> {
    return this.ub.request("POST", "/api/projects", {
      org_name: orgName,
      org_slug: orgSlug,
      project_name: projectName,
      project_slug: projectSlug,
    });
  }

  async list(): Promise<Project[]> {
    return this.ub.request("GET", "/api/projects");
  }

  async get(projectId: string): Promise<Project> {
    return this.ub.request("GET", `/api/projects/${projectId}`);
  }
}

class RAGAPI {
  constructor(private ub: UltraBase) {}

  async createSource(
    projectId: string,
    name: string,
    content: string,
    type = "text"
  ): Promise<{ id: string; chunk_count: number }> {
    return this.ub.request("POST", "/api/rag/sources", {
      project_id: projectId,
      name,
      content,
      type,
    });
  }

  async listSources(projectId: string): Promise<Source[]> {
    return this.ub.request("GET", "/api/rag/sources", undefined, {
      project_id: projectId,
    });
  }

  async getSource(sourceId: string): Promise<Source & { extracted_text?: string }> {
    return this.ub.request("GET", `/api/rag/sources/${sourceId}`);
  }

  async deleteSource(sourceId: string): Promise<boolean> {
    const res = await this.ub.request<{ deleted: boolean }>(
      "DELETE",
      `/api/rag/sources/${sourceId}`
    );
    return res.deleted;
  }

  async search(
    projectId: string,
    query: string,
    limit = 10
  ): Promise<SearchResult[]> {
    return this.ub.request("POST", "/api/rag/search", {
      project_id: projectId,
      query,
      limit,
    });
  }
}

class AgentsAPI {
  constructor(private ub: UltraBase) {}

  async create(
    projectId: string,
    name: string,
    opts?: {
      systemPrompt?: string;
      model?: string;
      tools?: string[];
      description?: string;
    }
  ): Promise<Agent> {
    return this.ub.request("POST", "/api/agents", {
      project_id: projectId,
      name,
      system_prompt: opts?.systemPrompt || "You are a helpful assistant.",
      model: opts?.model || "gpt-4o-mini",
      tools: opts?.tools || [],
      description: opts?.description,
    });
  }

  async list(projectId: string): Promise<Agent[]> {
    return this.ub.request("GET", "/api/agents", undefined, {
      project_id: projectId,
    });
  }

  async get(agentId: string): Promise<Agent> {
    return this.ub.request("GET", `/api/agents/${agentId}`);
  }

  async delete(agentId: string): Promise<boolean> {
    const res = await this.ub.request<{ deleted: boolean }>(
      "DELETE",
      `/api/agents/${agentId}`
    );
    return res.deleted;
  }

  async createSession(
    agentId: string,
    title?: string
  ): Promise<Session> {
    return this.ub.request("POST", `/api/agents/${agentId}/sessions`, {
      title,
    });
  }

  async listSessions(agentId: string): Promise<Session[]> {
    return this.ub.request("GET", `/api/agents/${agentId}/sessions`);
  }

  async listMessages(
    agentId: string,
    sessionId: string
  ): Promise<Record<string, unknown>[]> {
    return this.ub.request(
      "GET",
      `/api/agents/${agentId}/sessions/${sessionId}/messages`
    );
  }

  async *run(
    agentId: string,
    sessionId: string,
    message: string
  ): AsyncGenerator<Record<string, unknown>> {
    yield* this.ub.stream(
      `/api/agents/${agentId}/sessions/${sessionId}/run`,
      { message }
    );
  }

  async listRuns(agentId: string): Promise<RunResult[]> {
    return this.ub.request("GET", `/api/agents/${agentId}/runs`);
  }

  async getRun(runId: string): Promise<Record<string, unknown>> {
    return this.ub.request("GET", `/api/agents/runs/${runId}`);
  }
}

class WorkflowsAPI {
  constructor(private ub: UltraBase) {}

  async create(
    projectId: string,
    name: string,
    opts?: { graph?: unknown; description?: string }
  ): Promise<Workflow> {
    return this.ub.request("POST", "/api/workflows", {
      project_id: projectId,
      name,
      graph: opts?.graph || { nodes: [], edges: [] },
      description: opts?.description,
    });
  }

  async list(projectId: string): Promise<Workflow[]> {
    return this.ub.request("GET", "/api/workflows", undefined, {
      project_id: projectId,
    });
  }

  async get(workflowId: string): Promise<Workflow> {
    return this.ub.request("GET", `/api/workflows/${workflowId}`);
  }

  async update(
    workflowId: string,
    opts?: { name?: string; graph?: unknown; description?: string }
  ): Promise<Workflow> {
    return this.ub.request("PUT", `/api/workflows/${workflowId}`, opts);
  }

  async delete(workflowId: string): Promise<boolean> {
    const res = await this.ub.request<{ deleted: boolean }>(
      "DELETE",
      `/api/workflows/${workflowId}`
    );
    return res.deleted;
  }

  async deploy(workflowId: string): Promise<{ slug: string; url: string }> {
    return this.ub.request("POST", `/api/workflows/${workflowId}/deploy`);
  }

  async *run(
    workflowId: string,
    input?: Record<string, unknown>
  ): AsyncGenerator<Record<string, unknown>> {
    yield* this.ub.stream(`/api/workflows/${workflowId}/run`, {
      input: input || {},
    });
  }

  async copilot(
    projectId: string,
    description: string
  ): Promise<{ graph: unknown }> {
    return this.ub.request("POST", "/api/workflows/copilot", {
      project_id: projectId,
      description,
    });
  }
}

class StorageAPI {
  constructor(private ub: UltraBase) {}

  async listBuckets(): Promise<Record<string, unknown>[]> {
    return this.ub.request("GET", "/api/storage/buckets");
  }

  async listObjects(bucket: string): Promise<Record<string, unknown>[]> {
    return this.ub.request("GET", `/api/storage/objects/${bucket}`);
  }
}
