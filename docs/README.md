# UltraBase Documentation

> Agent-optimized docs — clear endpoints, request/response examples, copy-paste curl.

## Quick Start

```bash
git clone https://github.com/your-org/UltraBase.git
cd UltraBase
cp .env.example .env
# Edit .env with your secrets
make dev
```

## Documentation

- [API Reference](api.md) — Complete REST API with curl examples
- [MCP Server](mcp.md) — Let coding agents drive UltraBase
- [Python SDK](../packages/sdk-py/README.md) — Async Python client
- [TypeScript SDK](../packages/sdk-ts/README.md) — TypeScript client
- [Architecture](../ARCHITECTURE.md) — Technical architecture
- [Self-Hosting](self-hosting.md) — Docker Compose deployment

## Service Endpoints

| Service | URL | Purpose |
|---------|-----|---------|
| Kong (gateway) | http://localhost:8000 | Main entry point |
| FastAPI (direct) | http://localhost:8001 | RAG, agents, workflows |
| Next.js | http://localhost:3000 | Dashboard |
| PostgREST (via Kong) | http://localhost:8000/rest/v1/ | Auto REST API |
| GoTrue (via Kong) | http://localhost:8000/auth/v1/ | Authentication |

## Architecture

```
Dashboard (Next.js)  →  Kong (gateway)  →  FastAPI (API)
                                              ↓
                                         PostgreSQL 16
                                         + pgvector
                                         + RAG tables
                                         + Agent tables
                                         + Workflow tables
```

## Product Layers

1. **BaaS** — Auth, storage, auto REST API (via Supabase components)
2. **RAG** — Document upload, chunking, embedding, hybrid search
3. **Agents** — ReAct loop, tools, SSE streaming, run logging
4. **Workflows** — DAG executor, visual editor, deployable endpoints
