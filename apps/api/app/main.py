"""UltraBase API — FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.agents import router as agents_router
from app.api.auth import router as auth_router
from app.api.projects import router as projects_router
from app.api.rag import router as rag_router
from app.api.storage import router as storage_router
from app.api.workflows import router as workflows_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown hooks."""
    # Startup
    yield
    # Shutdown


app = FastAPI(
    title="UltraBase API",
    description="Postgres + RAG + agents + workflows for AI applications.",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(agents_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(projects_router, prefix="/api")
app.include_router(rag_router, prefix="/api")
app.include_router(storage_router, prefix="/api")
app.include_router(workflows_router, prefix="/api")


@app.get("/")
async def root():
    """Welcome endpoint."""
    return {
        "name": "UltraBase API",
        "version": "0.1.0",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "ok",
        "env": settings.api_env,
        "timestamp": datetime.now(UTC).isoformat(),
    }
