# UltraBase

> Postgres + RAG + agents + visual workflows, in one self-hostable backend.
> MIT-licensed. Bring your own LLM keys. Built for coding agents.

## What is UltraBase?

UltraBase is an open-source backend platform for AI applications — a self-hostable alternative to Powabase. It combines:

- **BaaS layer** — Per-project Postgres with Row Level Security, auth, object storage, realtime, and auto-generated REST API (powered by Supabase components).
- **RAG pipeline** — Upload documents, extract text, chunk, embed, and search with hybrid vector + keyword search and reranking.
- **Agent runtime** — ReAct-style agents with multiple LLMs, knowledge bases, tools, SSE streaming, and full run logging.
- **Workflow builder** — Visual DAG editor for trigger/condition/agent/HTTP/code nodes, deployable as HTTP endpoints.

## Quick Start

```bash
# Clone and start
git clone https://github.com/your-org/UltraBase.git
cd UltraBase
cp .env.example .env
make dev

# API is at http://localhost:8000
# Dashboard is at http://localhost:3000
```

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full architecture document.

## Development

```bash
make dev       # Start all services with Docker Compose
make down      # Stop all services
make test      # Run tests
make migrate   # Run database migrations
make lint      # Run linters
```

## Project Structure

```
UltraBase/
  apps/
    api/            # FastAPI: RAG + agents + workflows services
    web/            # Next.js dashboard
    mcp/            # MCP server for coding agents
  packages/
    sdk-py/         # Python client SDK
    sdk-ts/         # TypeScript client SDK
  infra/
    compose/        # docker-compose.yml + supabase stack
    helm/           # Helm chart (future)
  db/
    migrations/     # SQL migrations
  docs/             # Agent-optimized documentation
```

## License

MIT — see [LICENSE](LICENSE).
