"""Hybrid search — vector similarity + keyword search with Reciprocal Rank Fusion."""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.embed import get_embedding


@dataclass
class SearchResult:
    """A single search result."""

    chunk_id: str
    source_id: str
    source_name: str
    content: str
    chunk_index: int
    vector_rank: int | None
    keyword_rank: int | None
    fused_rank: float
    similarity: float | None


async def hybrid_search(
    session: AsyncSession,
    project_id: str,
    query: str,
    limit: int = 10,
    vector_weight: float = 0.7,
    keyword_weight: float = 0.3,
    rrf_k: int = 60,
) -> list[SearchResult]:
    """Perform hybrid search combining vector similarity and keyword search.

    Uses Reciprocal Rank Fusion (RRF) to combine results from both methods.

    Args:
        session: Database session
        project_id: Project to search within
        query: Search query text
        limit: Maximum number of results
        vector_weight: Weight for vector search in RRF
        keyword_weight: Weight for keyword search in RRF
        rrf_k: RRF constant (default 60)

    Returns:
        List of SearchResult ordered by fused rank
    """
    # Get query embedding
    query_embedding = await get_embedding(query)

    # Vector search — top candidates
    vector_results = await session.execute(
        text(
            """
            SELECT
                c.id as chunk_id,
                c.source_id,
                s.name as source_name,
                c.content,
                c.chunk_index,
                1 - (c.embedding <=> :embedding::vector) as similarity,
                ROW_NUMBER() OVER (ORDER BY c.embedding <=> :embedding::vector) as rank
            FROM public.rag_chunks c
            JOIN public.rag_sources s ON s.id = c.source_id
            WHERE c.project_id = :project_id
            AND c.embedding IS NOT NULL
            ORDER BY c.embedding <=> :embedding::vector
            LIMIT :limit
            """
        ),
        {
            "project_id": project_id,
            "embedding": str(query_embedding),
            "limit": limit * 3,  # fetch more candidates for fusion
        },
    )
    vector_rows = vector_results.all()

    # Keyword search — tsvector
    keyword_results = await session.execute(
        text(
            """
            SELECT
                c.id as chunk_id,
                c.source_id,
                s.name as source_name,
                c.content,
                c.chunk_index,
                ts_rank_cd(c.content_tsv, plainto_tsquery('english', :query)) as rank_score,
                ROW_NUMBER() OVER (
                    ORDER BY ts_rank_cd(c.content_tsv, plainto_tsquery('english', :query)) DESC
                ) as rank
            FROM public.rag_chunks c
            JOIN public.rag_sources s ON s.id = c.source_id
            WHERE c.project_id = :project_id
            AND c.content_tsv @@ plainto_tsquery('english', :query)
            ORDER BY ts_rank_cd(c.content_tsv, plainto_tsquery('english', :query)) DESC
            LIMIT :limit
            """
        ),
        {
            "project_id": project_id,
            "query": query,
            "limit": limit * 3,
        },
    )
    keyword_rows = keyword_results.all()

    # Build rank maps for RRF
    vector_ranks: dict[str, int] = {}
    keyword_ranks: dict[str, int] = {}
    chunk_data: dict[str, dict] = {}

    for row in vector_rows:
        cid = str(row.chunk_id)
        vector_ranks[cid] = row.rank
        chunk_data[cid] = {
            "chunk_id": cid,
            "source_id": str(row.source_id),
            "source_name": row.source_name,
            "content": row.content,
            "chunk_index": row.chunk_index,
            "similarity": float(row.similarity),
        }

    for row in keyword_rows:
        cid = str(row.chunk_id)
        keyword_ranks[cid] = row.rank
        if cid not in chunk_data:
            chunk_data[cid] = {
                "chunk_id": cid,
                "source_id": str(row.source_id),
                "source_name": row.source_name,
                "content": row.content,
                "chunk_index": row.chunk_index,
                "similarity": None,
            }

    # Compute RRF scores
    all_chunk_ids = set(vector_ranks.keys()) | set(keyword_ranks.keys())
    scored: list[tuple[str, float]] = []

    for cid in all_chunk_ids:
        v_rank = vector_ranks.get(cid)
        k_rank = keyword_ranks.get(cid)

        v_score = vector_weight / (rrf_k + v_rank) if v_rank else 0
        k_score = keyword_weight / (rrf_k + k_rank) if k_rank else 0
        fused = v_score + k_score
        scored.append((cid, fused))

    scored.sort(key=lambda x: x[1], reverse=True)

    # Build results
    results = []
    for cid, fused_score in scored[:limit]:
        data = chunk_data[cid]
        results.append(
            SearchResult(
                chunk_id=data["chunk_id"],
                source_id=data["source_id"],
                source_name=data["source_name"],
                content=data["content"],
                chunk_index=data["chunk_index"],
                vector_rank=vector_ranks.get(cid),
                keyword_rank=keyword_ranks.get(cid),
                fused_rank=fused_score,
                similarity=data["similarity"],
            )
        )

    return results
