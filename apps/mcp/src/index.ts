#!/usr/bin/env node

/**
 * UltraBase MCP Server — exposes UltraBase API as MCP tools for coding agents.
 *
 * Environment variables:
 *   ULTRABASE_URL   — API base URL (default: http://localhost:8001)
 *   ULTRABASE_TOKEN — JWT token for authentication
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

// =============================================================================
// Config
// =============================================================================

const BASE_URL = (process.env.ULTRABASE_URL || "http://localhost:8001").replace(
  /\/+$/,
  ""
);
const TOKEN = process.env.ULTRABASE_TOKEN || "";

async function api(
  method: string,
  path: string,
  body?: unknown,
  params?: Record<string, string>
): Promise<unknown> {
  const url = new URL(path, BASE_URL);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      url.searchParams.set(k, v);
    }
  }

  const res = await fetch(url.toString(), {
    method,
    headers: {
      Authorization: `Bearer ${TOKEN}`,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }

  return res.json();
}

// =============================================================================
// MCP Server
// =============================================================================

const server = new McpServer({
  name: "ultrabase",
  version: "0.1.0",
});

// -- Projects -----------------------------------------------------------------

server.tool(
  "list_projects",
  "List all projects in the UltraBase platform",
  {},
  async () => {
    const projects = await api("GET", "/api/projects");
    return {
      content: [
        { type: "text", text: JSON.stringify(projects, null, 2) },
      ],
    };
  }
);

server.tool(
  "create_project",
  "Create a new project with an organization",
  {
    org_name: z.string().describe("Organization name"),
    org_slug: z.string().describe("Organization slug (URL-safe)"),
    project_name: z.string().describe("Project name"),
    project_slug: z.string().describe("Project slug (URL-safe)"),
  },
  async ({ org_name, org_slug, project_name, project_slug }) => {
    const project = await api("POST", "/api/projects", {
      org_name,
      org_slug,
      project_name,
      project_slug,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(project, null, 2) },
      ],
    };
  }
);

// -- RAG (Documents & Search) -------------------------------------------------

server.tool(
  "upload_document",
  "Upload a text document to the RAG knowledge base for a project",
  {
    project_id: z.string().describe("Project ID"),
    name: z.string().describe("Document name"),
    content: z.string().describe("Document text content"),
    type: z.enum(["text", "url"]).default("text").describe("Source type"),
  },
  async ({ project_id, name, content, type }) => {
    const result = await api("POST", "/api/rag/sources", {
      project_id,
      name,
      content,
      type,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(result, null, 2) },
      ],
    };
  }
);

server.tool(
  "list_documents",
  "List all RAG sources (documents) for a project",
  {
    project_id: z.string().describe("Project ID"),
  },
  async ({ project_id }) => {
    const sources = await api("GET", "/api/rag/sources", undefined, {
      project_id,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(sources, null, 2) },
      ],
    };
  }
);

server.tool(
  "search_knowledge_base",
  "Search the project's knowledge base using hybrid vector + keyword search",
  {
    project_id: z.string().describe("Project ID"),
    query: z.string().describe("Search query"),
    limit: z.number().default(5).describe("Max results"),
  },
  async ({ project_id, query, limit }) => {
    const results = await api("POST", "/api/rag/search", {
      project_id,
      query,
      limit,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(results, null, 2) },
      ],
    };
  }
);

// -- Agents -------------------------------------------------------------------

server.tool(
  "create_agent",
  "Create an AI agent with tools and a system prompt",
  {
    project_id: z.string().describe("Project ID"),
    name: z.string().describe("Agent name"),
    system_prompt: z
      .string()
      .default("You are a helpful assistant.")
      .describe("System prompt"),
    model: z.string().default("gpt-4o-mini").describe("LLM model"),
    tools: z
      .array(z.string())
      .default(["knowledge_base_search"])
      .describe("Available tools"),
  },
  async ({ project_id, name, system_prompt, model, tools }) => {
    const agent = await api("POST", "/api/agents", {
      project_id,
      name,
      system_prompt,
      model,
      tools,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(agent, null, 2) },
      ],
    };
  }
);

server.tool(
  "list_agents",
  "List all agents for a project",
  {
    project_id: z.string().describe("Project ID"),
  },
  async ({ project_id }) => {
    const agents = await api("GET", "/api/agents", undefined, {
      project_id,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(agents, null, 2) },
      ],
    };
  }
);

server.tool(
  "chat_with_agent",
  "Send a message to an agent and get the response (non-streaming). Creates a new session automatically.",
  {
    agent_id: z.string().describe("Agent ID"),
    message: z.string().describe("Message to send"),
  },
  async ({ agent_id, message }) => {
    // Create a session
    const session = (await api("POST", `/api/agents/${agent_id}/sessions`, {
      title: "MCP session",
    })) as { id: string };

    // Run the agent (collect final output from SSE)
    const url = `${BASE_URL}/api/agents/${agent_id}/sessions/${session.id}/run`;
    const res = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${TOKEN}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message }),
    });

    if (!res.ok) {
      const text = await res.text();
      throw new Error(`API error ${res.status}: ${text}`);
    }

    // Read SSE stream and collect the final content
    const reader = res.body?.getReader();
    const decoder = new TextDecoder();
    let finalContent = "";
    let buffer = "";

    if (reader) {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              if (data.content && !data.iteration && !data.name) {
                finalContent = data.content;
              }
              if (data.run_id && data.content) {
                finalContent = data.content;
              }
            } catch {
              // ignore
            }
          }
        }
      }
    }

    return {
      content: [{ type: "text", text: finalContent || "No response from agent." }],
    };
  }
);

// -- Workflows ----------------------------------------------------------------

server.tool(
  "create_workflow",
  "Create a new workflow definition",
  {
    project_id: z.string().describe("Project ID"),
    name: z.string().describe("Workflow name"),
    description: z.string().optional().describe("Description"),
    graph: z
      .object({
        nodes: z.array(z.unknown()),
        edges: z.array(z.unknown()),
      })
      .optional()
      .describe("Workflow graph with nodes and edges"),
  },
  async ({ project_id, name, description, graph }) => {
    const workflow = await api("POST", "/api/workflows", {
      project_id,
      name,
      description,
      graph: graph || { nodes: [], edges: [] },
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(workflow, null, 2) },
      ],
    };
  }
);

server.tool(
  "deploy_workflow",
  "Deploy a workflow as a callable HTTP endpoint",
  {
    workflow_id: z.string().describe("Workflow ID"),
  },
  async ({ workflow_id }) => {
    const result = await api("POST", `/api/workflows/${workflow_id}/deploy`);
    return {
      content: [
        { type: "text", text: JSON.stringify(result, null, 2) },
      ],
    };
  }
);

server.tool(
  "generate_workflow",
  "Use AI to generate a workflow graph from a natural language description",
  {
    project_id: z.string().describe("Project ID"),
    description: z
      .string()
      .describe("Natural language description of the workflow"),
  },
  async ({ project_id, description }) => {
    const result = await api("POST", "/api/workflows/copilot", {
      project_id,
      description,
    });
    return {
      content: [
        { type: "text", text: JSON.stringify(result, null, 2) },
      ],
    };
  }
);

// -- Storage ------------------------------------------------------------------

server.tool(
  "list_storage_buckets",
  "List all storage buckets",
  {},
  async () => {
    const buckets = await api("GET", "/api/storage/buckets");
    return {
      content: [
        { type: "text", text: JSON.stringify(buckets, null, 2) },
      ],
    };
  }
);

// =============================================================================
// Start
// =============================================================================

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("UltraBase MCP server running on stdio");
}

main().catch((err) => {
  console.error("Fatal:", err);
  process.exit(1);
});
