# UltraBase API Reference

> Complete API reference with curl examples. All endpoints under `http://localhost:8001`.
> Authenticated endpoints require `Authorization: Bearer <jwt_token>`.

## Authentication

### Sign Up

```bash
curl -X POST http://localhost:8000/auth/v1/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "secure-password"}'
```

### Sign In

```bash
curl -X POST "http://localhost:8000/auth/v1/token?grant_type=password" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "secure-password"}'
```

Response contains `access_token` — use it as `TOKEN` below.

### Get Current User

```bash
curl http://localhost:8001/api/auth/me \
  -H "Authorization: Bearer $TOKEN"
```

## Projects

### Create Project

```bash
curl -X POST http://localhost:8001/api/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "org_name": "My Org",
    "org_slug": "my-org",
    "project_name": "My Project",
    "project_slug": "my-project"
  }'
```

### List Projects

```bash
curl http://localhost:8001/api/projects \
  -H "Authorization: Bearer $TOKEN"
```

### Get Project

```bash
curl http://localhost:8001/api/projects/$PROJECT_ID \
  -H "Authorization: Bearer $TOKEN"
```

## RAG — Documents & Search

### Upload Document (text)

```bash
curl -X POST http://localhost:8001/api/rag/sources \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "'$PROJECT_ID'",
    "name": "My Document",
    "type": "text",
    "content": "UltraBase is an open-source AI backend platform..."
  }'
```

### Upload Document (URL)

```bash
curl -X POST http://localhost:8001/api/rag/sources \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "'$PROJECT_ID'",
    "name": "Example Page",
    "type": "url",
    "content": "https://example.com/article"
  }'
```

### Upload File

```bash
curl -X POST "http://localhost:8001/api/rag/sources/upload?project_id=$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@document.pdf"
```

### List Sources

```bash
curl "http://localhost:8001/api/rag/sources?project_id=$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN"
```

### Get Source Detail

```bash
curl http://localhost:8001/api/rag/sources/$SOURCE_ID \
  -H "Authorization: Bearer $TOKEN"
```

### Delete Source

```bash
curl -X DELETE http://localhost:8001/api/rag/sources/$SOURCE_ID \
  -H "Authorization: Bearer $TOKEN"
```

### Search

```bash
curl -X POST http://localhost:8001/api/rag/search \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "'$PROJECT_ID'",
    "query": "What is UltraBase?",
    "limit": 5
  }'
```

## Agents

### Create Agent

```bash
curl -X POST http://localhost:8001/api/agents \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "'$PROJECT_ID'",
    "name": "Q&A Agent",
    "system_prompt": "Answer questions using the knowledge base.",
    "model": "gpt-4o-mini",
    "tools": ["knowledge_base_search", "calculator"]
  }'
```

### List Agents

```bash
curl "http://localhost:8001/api/agents?project_id=$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN"
```

### Create Session

```bash
curl -X POST http://localhost:8001/api/agents/$AGENT_ID/sessions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "My conversation"}'
```

### Run Agent (SSE stream)

```bash
curl -X POST http://localhost:8001/api/agents/$AGENT_ID/sessions/$SESSION_ID/run \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "What is UltraBase?"}'
```

### List Runs

```bash
curl http://localhost:8001/api/agents/$AGENT_ID/runs \
  -H "Authorization: Bearer $TOKEN"
```

## Workflows

### Create Workflow

```bash
curl -X POST http://localhost:8001/api/workflows \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "'$PROJECT_ID'",
    "name": "My Workflow",
    "graph": {
      "nodes": [
        {"id": "trigger_1", "type": "trigger", "position": {"x": 250, "y": 50}, "data": {"label": "Start", "config": {}}}
      ],
      "edges": []
    }
  }'
```

### Deploy Workflow

```bash
curl -X POST http://localhost:8001/api/workflows/$WORKFLOW_ID/deploy \
  -H "Authorization: Bearer $TOKEN"
```

### Call Deployed Workflow (no auth)

```bash
curl -X POST http://localhost:8001/api/workflows/deployed/$SLUG \
  -H "Content-Type: application/json" \
  -d '{"query": "Hello"}'
```

### Generate Workflow with AI

```bash
curl -X POST http://localhost:8001/api/workflows/copilot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "'$PROJECT_ID'",
    "description": "Create a workflow that searches documents and sends the result to an HTTP endpoint"
  }'
```

## Storage

### List Buckets

```bash
curl http://localhost:8001/api/storage/buckets \
  -H "Authorization: Bearer $TOKEN"
```

### Upload File

```bash
curl -X POST "http://localhost:8001/api/storage/upload?bucket=default" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@photo.jpg"
```

### List Objects

```bash
curl http://localhost:8001/api/storage/objects/default \
  -H "Authorization: Bearer $TOKEN"
```
