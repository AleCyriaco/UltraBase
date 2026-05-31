# UltraBase Documentation

> Agent-optimized docs — clear endpoints, request/response examples, copy-paste curl.

## Quick Links

- [Architecture](../ARCHITECTURE.md) — Technical architecture and choices
- [API Reference](api.md) — REST API endpoints
- [Self-Hosting Guide](self-hosting.md) — Docker Compose deployment

## Getting Started

```bash
# Clone and start
git clone https://github.com/your-org/UltraBase.git
cd UltraBase
cp .env.example .env
make dev

# API at http://localhost:8000
# Dashboard at http://localhost:3000
# Auth at http://localhost:8000/auth/v1/
# REST at http://localhost:8000/rest/v1/
```

## Service Endpoints

| Service | URL | Purpose |
|---------|-----|---------|
| Kong (gateway) | http://localhost:8000 | Main entry point |
| FastAPI (direct) | http://localhost:8001 | RAG, agents, workflows |
| Next.js | http://localhost:3000 | Dashboard |
| PostgREST (via Kong) | http://localhost:8000/rest/v1/ | Auto REST API |
| GoTrue (via Kong) | http://localhost:8000/auth/v1/ | Authentication |

## Health Check

```bash
curl http://localhost:8001/health
# {"status": "ok", "env": "development", "timestamp": "..."}
```
