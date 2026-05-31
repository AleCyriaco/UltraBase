# UltraBase API Reference

> Auto-generated from FastAPI at http://localhost:8001/docs when the server is running.

## Core Endpoints

### Health Check

```
GET /health
```

**Response:**
```json
{
  "status": "ok",
  "env": "development",
  "timestamp": "2026-05-31T12:00:00+00:00"
}
```

### Root

```
GET /
```

**Response:**
```json
{
  "name": "UltraBase API",
  "version": "0.1.0",
  "docs": "/docs"
}
```

## Auth (via Kong → GoTrue)

### Sign Up

```
POST /auth/v1/signup
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure-password"
}
```

### Sign In

```
POST /auth/v1/token?grant_type=password
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure-password"
}
```

## REST API (via Kong → PostgREST)

All tables in the `public` schema are auto-exposed at `/rest/v1/`.

```
GET /rest/v1/organizations
Authorization: Bearer <jwt-token>
```

## Application API (via Kong → FastAPI)

All application endpoints are available at `/api/`.

> RAG, agent, and workflow endpoints will be documented as they are built in Phases 2-4.
