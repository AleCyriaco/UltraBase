"""Tests for RAG pipeline — extraction, chunking, and endpoints."""

import pytest

from app.rag.chunk import chunk_text, estimate_tokens
from app.rag.extract import detect_type

# =============================================================================
# Chunking tests
# =============================================================================


def test_chunk_short_text():
    """Text shorter than chunk_size returns a single chunk."""
    text = "Hello world"
    chunks = chunk_text(text, chunk_size=100)
    assert chunks == ["Hello world"]


def test_chunk_long_text():
    """Long text is split into multiple chunks."""
    text = "word " * 200  # ~1000 chars
    chunks = chunk_text(text, chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1
    # overlap can make chunks slightly larger than chunk_size
    for chunk in chunks:
        assert len(chunk) <= 350


def test_chunk_empty_text():
    """Empty text returns no chunks."""
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_chunk_preserves_content():
    """All content is preserved across chunks."""
    text = "First paragraph.\n\nSecond paragraph.\n\nThird paragraph."
    chunks = chunk_text(text, chunk_size=30, chunk_overlap=0)
    combined = " ".join(chunks)
    assert "First paragraph" in combined
    assert "Second paragraph" in combined
    assert "Third paragraph" in combined


def test_estimate_tokens():
    """Token estimation returns reasonable values."""
    assert estimate_tokens("hello") >= 1
    assert estimate_tokens("a" * 100) > 10


# =============================================================================
# Type detection tests
# =============================================================================


def test_detect_type():
    """File type detection works for common extensions."""
    assert detect_type("document.pdf") == "pdf"
    assert detect_type("report.docx") == "docx"
    assert detect_type("page.html") == "html"
    assert detect_type("notes.txt") == "text"
    assert detect_type("readme.md") == "text"
    assert detect_type("unknown.xyz") == "text"


# =============================================================================
# Endpoint tests (auth only — no DB)
# =============================================================================


@pytest.mark.asyncio
async def test_search_unauthenticated(client):
    """POST /api/rag/search without token returns 401."""
    response = await client.post(
        "/api/rag/search",
        json={"project_id": "00000000-0000-0000-0000-000000000000", "query": "test"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_sources_unauthenticated(client):
    """GET /api/rag/sources without token returns 401."""
    response = await client.get(
        "/api/rag/sources",
        params={"project_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_source_unauthenticated(client):
    """POST /api/rag/sources without token returns 401."""
    response = await client.post(
        "/api/rag/sources",
        json={
            "name": "test.txt",
            "type": "text",
            "content": "hello",
            "project_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_source_unauthenticated(client):
    """GET /api/rag/sources/<id> without token returns 401."""
    response = await client.get("/api/rag/sources/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 401
