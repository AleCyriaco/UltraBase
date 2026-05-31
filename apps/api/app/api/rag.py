"""RAG pipeline API endpoints."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import User, get_current_user
from app.core.config import settings
from app.core.database import get_session
from app.rag.chunk import chunk_text, estimate_tokens
from app.rag.embed import get_embeddings
from app.rag.extract import detect_type, extract_text
from app.rag.search import hybrid_search

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rag", tags=["rag"])


# =============================================================================
# Request/Response schemas
# =============================================================================


class CreateSourceRequest(BaseModel):
    """Request to create a source from a URL or text."""

    name: str
    type: str  # url, text
    content: str  # URL string or text content
    project_id: str


class SourceResponse(BaseModel):
    """Source response."""

    id: str
    project_id: str
    name: str
    type: str
    status: str
    error_message: str | None
    metadata: dict
    created_at: str


class SearchRequest(BaseModel):
    """Search request."""

    project_id: str
    query: str
    limit: int = 10


class SearchResultResponse(BaseModel):
    """Search result item."""

    chunk_id: str
    source_id: str
    source_name: str
    content: str
    chunk_index: int
    similarity: float | None
    fused_rank: float


# =============================================================================
# Endpoints
# =============================================================================


@router.post("/sources", status_code=status.HTTP_201_CREATED)
async def create_source_from_text(
    req: CreateSourceRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Create a source from a URL or text content and process it."""
    # Verify user has access to this project
    await _verify_project_access(session, req.project_id, user.id)

    # Create source record
    result = await session.execute(
        text(
            """
            INSERT INTO public.rag_sources (project_id, name, type, status)
            VALUES (:project_id, :name, :type, 'processing')
            RETURNING id, project_id, name, type, status, created_at
            """
        ),
        {
            "project_id": req.project_id,
            "name": req.name,
            "type": req.type,
        },
    )
    source = result.first()
    source_id = str(source.id)

    try:
        # Extract text
        if req.type == "url":
            raw_content = req.content.encode("utf-8")
        else:
            raw_content = req.content.encode("utf-8")

        extracted = await extract_text(raw_content, req.name, req.type)

        # Chunk
        chunks = chunk_text(extracted, settings.chunk_size, settings.chunk_overlap)

        if not chunks:
            await session.execute(
                text(
                    """UPDATE public.rag_sources
                    SET status = 'error', error_message = 'No text extracted'
                    WHERE id = :id"""
                ),
                {"id": source_id},
            )
            await session.commit()
            raise HTTPException(status_code=400, detail="No text could be extracted")

        # Get embeddings
        embeddings = await get_embeddings(chunks)

        # Store chunks with embeddings
        for i, (chunk_content, embedding) in enumerate(zip(chunks, embeddings)):
            token_count = estimate_tokens(chunk_content)
            await session.execute(
                text(
                    """
                    INSERT INTO public.rag_chunks
                        (source_id, project_id, content, embedding, token_count, chunk_index)
                    VALUES (:source_id, :project_id, :content,
                            :embedding::vector, :token_count, :chunk_index)
                    """
                ),
                {
                    "source_id": source_id,
                    "project_id": req.project_id,
                    "content": chunk_content,
                    "embedding": str(embedding),
                    "token_count": token_count,
                    "chunk_index": i,
                },
            )

        # Update source status
        await session.execute(
            text(
                """
                UPDATE public.rag_sources
                SET status = 'ready', extracted_text = :extracted_text,
                    original_text = :original_text,
                    metadata = jsonb_build_object('chunk_count', :chunk_count)
                WHERE id = :id
                """
            ),
            {
                "id": source_id,
                "extracted_text": extracted[:10000],  # store first 10k chars
                "original_text": req.content[:10000],
                "chunk_count": len(chunks),
            },
        )

        await session.commit()

        return {
            "id": source_id,
            "project_id": req.project_id,
            "name": req.name,
            "type": req.type,
            "status": "ready",
            "chunk_count": len(chunks),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to process source")
        await session.execute(
            text(
                """UPDATE public.rag_sources
                SET status = 'error', error_message = :error
                WHERE id = :id"""
            ),
            {"id": source_id, "error": str(e)},
        )
        await session.commit()
        raise HTTPException(status_code=500, detail=f"Processing failed: {e}")


@router.post("/sources/upload", status_code=status.HTTP_201_CREATED)
async def upload_source(
    file: UploadFile,
    project_id: str = Query(...),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Upload a file as a RAG source."""
    await _verify_project_access(session, project_id, user.id)

    filename = file.filename or "unnamed.txt"
    source_type = detect_type(filename)
    content = await file.read()

    # Create source record
    result = await session.execute(
        text(
            """
            INSERT INTO public.rag_sources (project_id, name, type, status)
            VALUES (:project_id, :name, :type, 'processing')
            RETURNING id
            """
        ),
        {"project_id": project_id, "name": filename, "type": source_type},
    )
    source_id = str(result.first().id)

    try:
        # Extract text
        extracted = await extract_text(content, filename, source_type)

        # Chunk
        chunks = chunk_text(extracted, settings.chunk_size, settings.chunk_overlap)

        if not chunks:
            await session.execute(
                text(
                    """UPDATE public.rag_sources
                    SET status = 'error', error_message = 'No text extracted'
                    WHERE id = :id"""
                ),
                {"id": source_id},
            )
            await session.commit()
            raise HTTPException(status_code=400, detail="No text could be extracted from file")

        # Get embeddings
        embeddings = await get_embeddings(chunks)

        # Store chunks
        for i, (chunk_content, embedding) in enumerate(zip(chunks, embeddings)):
            token_count = estimate_tokens(chunk_content)
            await session.execute(
                text(
                    """
                    INSERT INTO public.rag_chunks
                        (source_id, project_id, content, embedding, token_count, chunk_index)
                    VALUES (:source_id, :project_id, :content,
                            :embedding::vector, :token_count, :chunk_index)
                    """
                ),
                {
                    "source_id": source_id,
                    "project_id": project_id,
                    "content": chunk_content,
                    "embedding": str(embedding),
                    "token_count": token_count,
                    "chunk_index": i,
                },
            )

        # Update source
        await session.execute(
            text(
                """
                UPDATE public.rag_sources
                SET status = 'ready', extracted_text = :extracted_text,
                    original_text = :original_text,
                    metadata = jsonb_build_object('chunk_count', :chunk_count)
                WHERE id = :id
                """
            ),
            {
                "id": source_id,
                "extracted_text": extracted[:10000],
                "original_text": content.decode("utf-8", errors="replace")[:10000],
                "chunk_count": len(chunks),
            },
        )

        await session.commit()

        return {
            "id": source_id,
            "project_id": project_id,
            "name": filename,
            "type": source_type,
            "status": "ready",
            "chunk_count": len(chunks),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to process uploaded file")
        await session.execute(
            text(
                """UPDATE public.rag_sources
                SET status = 'error', error_message = :error
                WHERE id = :id"""
            ),
            {"id": source_id, "error": str(e)},
        )
        await session.commit()
        raise HTTPException(status_code=500, detail=f"Processing failed: {e}")


@router.get("/sources")
async def list_sources(
    project_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all RAG sources for a project."""
    await _verify_project_access(session, project_id, user.id)

    result = await session.execute(
        text(
            """
            SELECT id, project_id, name, type, status, error_message, metadata, created_at
            FROM public.rag_sources
            WHERE project_id = :project_id
            ORDER BY created_at DESC
            """
        ),
        {"project_id": project_id},
    )
    rows = result.all()
    return [
        {
            "id": str(r.id),
            "project_id": str(r.project_id),
            "name": r.name,
            "type": r.type,
            "status": r.status,
            "error_message": r.error_message,
            "metadata": r.metadata or {},
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/sources/{source_id}")
async def get_source(
    source_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get source detail with extracted text."""
    result = await session.execute(
        text(
            """
            SELECT id, project_id, name, type, status, error_message,
                   original_text, extracted_text, metadata, created_at
            FROM public.rag_sources
            WHERE id = :id
            """
        ),
        {"id": str(source_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Source not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    return {
        "id": str(row.id),
        "project_id": str(row.project_id),
        "name": row.name,
        "type": row.type,
        "status": row.status,
        "error_message": row.error_message,
        "original_text": row.original_text,
        "extracted_text": row.extracted_text,
        "metadata": row.metadata or {},
        "created_at": row.created_at.isoformat(),
    }


@router.delete("/sources/{source_id}")
async def delete_source(
    source_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete a source and its chunks."""
    result = await session.execute(
        text("SELECT project_id FROM public.rag_sources WHERE id = :id"),
        {"id": str(source_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Source not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    await session.execute(
        text("DELETE FROM public.rag_sources WHERE id = :id"),
        {"id": str(source_id)},
    )
    await session.commit()

    return {"deleted": True}


@router.get("/chunks/{source_id}")
async def list_chunks(
    source_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all chunks for a source."""
    result = await session.execute(
        text("SELECT project_id FROM public.rag_sources WHERE id = :id"),
        {"id": str(source_id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Source not found")

    await _verify_project_access(session, str(row.project_id), user.id)

    result = await session.execute(
        text(
            """
            SELECT id, source_id, content, token_count, chunk_index, created_at
            FROM public.rag_chunks
            WHERE source_id = :source_id
            ORDER BY chunk_index
            """
        ),
        {"source_id": str(source_id)},
    )
    rows = result.all()
    return [
        {
            "id": str(r.id),
            "source_id": str(r.source_id),
            "content": r.content,
            "token_count": r.token_count,
            "chunk_index": r.chunk_index,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/search")
async def search(
    req: SearchRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Perform hybrid search across a project's RAG sources."""
    await _verify_project_access(session, req.project_id, user.id)

    results = await hybrid_search(
        session=session,
        project_id=req.project_id,
        query=req.query,
        limit=req.limit,
    )

    return [
        {
            "chunk_id": r.chunk_id,
            "source_id": r.source_id,
            "source_name": r.source_name,
            "content": r.content,
            "chunk_index": r.chunk_index,
            "similarity": r.similarity,
            "fused_rank": r.fused_rank,
        }
        for r in results
    ]


# =============================================================================
# Helpers
# =============================================================================


async def _verify_project_access(session: AsyncSession, project_id: str, user_id: UUID):
    """Verify the user has access to the project."""
    result = await session.execute(
        text(
            """
            SELECT 1 FROM public.project_members
            WHERE project_id = :project_id AND user_id = :user_id
            """
        ),
        {"project_id": project_id, "user_id": str(user_id)},
    )
    if not result.first():
        raise HTTPException(status_code=403, detail="Access denied")
