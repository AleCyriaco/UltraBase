# UltraBase — Architecture

> Concrete technical choices for the platform. Updated as the project evolves.

## Overview

UltraBase is a monorepo containing four product layers built on a shared Postgres foundation:

1. **BaaS layer** — wraps self-hosted Supabase components (GoTrue, PostgREST, Storage)
2. **RAG pipeline** — document ingestion, chunking, embedding, hybrid search
3. **Agent runtime** — ReAct-style agents with tools, streaming, and logging
4. **Workflow builder** — visual DAG executor with NL copilot

## Tech Stack

### Database

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Postgres** | 16 via `supabase/postgres:16` | Includes pgvector, pg_trgm, pg_cron pre-installed |
| **Vector index** | pgvector HNSW | Production-grade, in-database, no external service |
| **Keyword search** | `tsvector` + `pg_trgm` | Built-in, no extensions needed beyond what Supabase ships |
| **Hybrid fusion** | Reciprocal Rank Fusion (RRF) | Simple, effective, no tuning needed |
| **Multi-tenancy** | Schema-per-project + Row Level Security | Supabase-native pattern |

### BaaS Layer (Supabase components)

| Service | Image | Port | Role |
|---------|-------|------|------|
| **Kong** | `kong:2.8` | 8000 (API gateway) | Routes requests to auth, rest, storage |
| **GoTrue** | `supabase/gotrue` | — (via Kong) | Authentication (signup, login, JWT) |
| **PostgREST** | `postgrest/postgrest` | — (via Kong) | Auto-generated REST API from Postgres schema |
| **Postgres** | `supabase/postgres:16` | 5432 | Database |

> Realtime, Storage, and other Supabase services are added in Phase 1.

### Application Services

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **API framework** | FastAPI (Python 3.12) | Async, Pydantic v2, OpenAPI auto-docs |
| **ORM** | SQLAlchemy 2.0 (async) | Mature, async support, Alembic for migrations |
| **DB driver** | asyncpg | Fastest async Postgres driver for Python |
| **LLM gateway** | LiteLLM | Single abstraction for all LLM providers |
| **Embeddings** | sentence-transformers (local) / LiteLLM (remote) | Pluggable, BGE-M3 default |
| **Reranking** | cross-encoder (local) / Cohere/Jina (remote) | Pluggable |
| **Agent loop** | Custom ReAct in FastAPI | Transparent, debuggable, no black box |
| **Streaming** | sse-starlette | Standard SSE for agent output |
| **Document extraction** | docling | PDF, Office, images — single library |

### Frontend

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Framework** | Next.js 14 (App Router) | Server components, streaming, good DX |
| **Language** | TypeScript | Type safety across the stack |
| **Styling** | Tailwind CSS + shadcn/ui | Rapid UI development, accessible components |
| **Workflow editor** | React Flow (xyflow) | Battle-tested node-based editor |
| **State** | Zustand | Lightweight, no boilerplate |

### Infrastructure

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Container runtime** | Docker Compose | Single-host dev and production |
| **API gateway** | Kong | Matches Supabase architecture |
| **Python package manager** | uv | Fast, reliable, lockfile-based |
| **Node package manager** | pnpm | Efficient monorepo support |
| **Migrations** | Alembic | Standard Python migration tool |

## Data Model

### Public Schema

```
organizations
  id, name, slug, created_at, updated_at

projects
  id, org_id (FK), name, slug, created_at, updated_at

project_members
  id, project_id (FK), user_id (FK), role (owner/admin/member)
```

### Storage Schema

```
storage.buckets
  id, name, public, file_size_limit, allowed_mime_types, created_at, updated_at

storage.objects
  id, bucket_id (FK), name, owner, size, mime_type, created_at, updated_at
```

All multi-tenant tables use RLS policies filtering by `project_id` via the JWT's `sub` claim. Storage objects use owner-based RLS.

## Service Architecture

```
                    ┌──────────────┐
                    │   Next.js    │ :3000
                    │  Dashboard   │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │     Kong     │ :8000
                    │ API Gateway  │
                    └──┬───┬───┬───┘
                       │   │   │
              ┌────────┘   │   └────────┐
              │            │            │
       ┌──────▼──┐  ┌──────▼──┐  ┌──────▼──┐
       │ GoTrue  │  │PostgREST│  │ FastAPI  │
       │  Auth   │  │  REST   │  │   API    │
       └────┬────┘  └────┬────┘  └────┬─────┘
            │            │            │
            └────────────┼────────────┘
                         │
                  ┌──────▼───────┐
                  │  PostgreSQL  │ :5432
                  │   + pgvector │
                  └──────────────┘
```

## Deviations from Original Prompt

| Deviation | Reason |
|-----------|--------|
| Kong on port 8000, FastAPI on internal port | Kong is the single entry point; FastAPI is routed through Kong at `/api/*` |
| Alembic instead of sqitch | Python ecosystem standard; integrates with SQLAlchemy models |
| No Supabase Studio | We build our own dashboard |
| pnpm instead of npm | Better monorepo support and faster installs |

## Environment Variables

See [`.env.example`](.env.example) for the complete list with documentation.
