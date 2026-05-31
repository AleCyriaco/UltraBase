"""Embedding client — calls an OpenAI-compatible embedding API."""

import httpx

from app.core.config import settings


async def get_embeddings(texts: list[str]) -> list[list[float]]:
    """Get embeddings for a list of texts.

    Calls an OpenAI-compatible /embeddings endpoint.

    Args:
        texts: List of text strings to embed

    Returns:
        List of embedding vectors (list of floats)

    Raises:
        httpx.HTTPStatusError: If the API returns an error
    """
    if not texts:
        return []

    url = f"{settings.embedding_base_url.rstrip('/')}/embeddings"
    headers = {
        "Content-Type": "application/json",
    }
    if settings.embedding_api_key:
        headers["Authorization"] = f"Bearer {settings.embedding_api_key}"

    payload = {
        "model": settings.embedding_model,
        "input": texts,
    }

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    # Sort by index to ensure order matches input
    embeddings_data = sorted(data["data"], key=lambda x: x["index"])
    return [item["embedding"] for item in embeddings_data]


async def get_embedding(text: str) -> list[float]:
    """Get embedding for a single text."""
    embeddings = await get_embeddings([text])
    return embeddings[0] if embeddings else []
