# UltraBase MCP Server

The UltraBase MCP server exposes the platform's API as [MCP tools](https://modelcontextprotocol.io) so coding agents (Claude Code, Cursor, Codex) can drive UltraBase without hand-holding.

## Setup

```bash
cd apps/mcp
npm install
npm run build
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ULTRABASE_URL` | `http://localhost:8001` | API base URL |
| `ULTRABASE_TOKEN` | — | JWT token for authentication |

## Usage with Claude Code

Add to your MCP settings:

```json
{
  "mcpServers": {
    "ultrabase": {
      "command": "node",
      "args": ["/path/to/UltraBase/apps/mcp/dist/index.js"],
      "env": {
        "ULTRABASE_URL": "http://localhost:8001",
        "ULTRABASE_TOKEN": "your-jwt-token"
      }
    }
  }
}
```

## Available Tools

| Tool | Description |
|------|-------------|
| `list_projects` | List all projects |
| `create_project` | Create a new project with organization |
| `upload_document` | Upload text to the RAG knowledge base |
| `list_documents` | List documents in a project |
| `search_knowledge_base` | Hybrid vector + keyword search |
| `create_agent` | Create an AI agent with tools |
| `list_agents` | List agents in a project |
| `chat_with_agent` | Send a message and get a response |
| `create_workflow` | Create a workflow definition |
| `deploy_workflow` | Deploy a workflow as HTTP endpoint |
| `generate_workflow` | AI-generate a workflow from text |
| `list_storage_buckets` | List storage buckets |

## Example: Coding Agent Session

A coding agent can:
1. `list_projects` to find the project
2. `upload_document` to ingest knowledge
3. `create_agent` with `knowledge_base_search` tool
4. `chat_with_agent` to ask questions about the documents
5. `create_workflow` + `deploy_workflow` to automate processes
