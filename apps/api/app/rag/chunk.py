"""Text chunking for RAG pipeline."""


def chunk_text(
    text: str,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> list[str]:
    """Split text into chunks using a recursive character splitter.

    Args:
        text: Input text to chunk
        chunk_size: Maximum characters per chunk
        chunk_overlap: Character overlap between chunks

    Returns:
        List of text chunks
    """
    if not text or not text.strip():
        return []

    # Clean the text
    text = text.strip()

    # If text is shorter than chunk_size, return as single chunk
    if len(text) <= chunk_size:
        return [text]

    # Split separators in order of preference
    separators = ["\n\n", "\n", ". ", " ", ""]
    return _recursive_split(text, separators, chunk_size, chunk_overlap)


def _recursive_split(
    text: str,
    separators: list[str],
    chunk_size: int,
    chunk_overlap: int,
) -> list[str]:
    """Recursively split text using progressively weaker separators."""
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    # Find the best separator
    separator = separators[0] if separators else ""
    remaining_separators = separators[1:] if len(separators) > 1 else [""]

    # Split by the current separator
    if separator:
        splits = text.split(separator)
    else:
        # Character-level split as last resort
        splits = [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    # Merge small splits into chunks
    chunks = []
    current_chunk = ""

    for split in splits:
        split = split.strip()
        if not split:
            continue

        # If a single split is too large, recurse with weaker separator
        if len(split) > chunk_size:
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = ""
            sub_chunks = _recursive_split(split, remaining_separators, chunk_size, chunk_overlap)
            chunks.extend(sub_chunks)
            continue

        # Try to add to current chunk
        candidate = f"{current_chunk}{separator}{split}" if current_chunk else split

        if len(candidate) <= chunk_size:
            current_chunk = candidate
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = split

    if current_chunk and current_chunk.strip():
        chunks.append(current_chunk.strip())

    # Apply overlap by re-including the end of each chunk at the start of the next
    if chunk_overlap > 0 and len(chunks) > 1:
        overlapped = [chunks[0]]
        for i in range(1, len(chunks)):
            prev = chunks[i - 1]
            overlap_text = prev[-chunk_overlap:] if len(prev) > chunk_overlap else prev
            # Find a clean break point in the overlap
            for sep in ["\n", ". ", " "]:
                idx = overlap_text.find(sep)
                if idx > 0:
                    overlap_text = overlap_text[idx + len(sep) :]
                    break
            overlapped.append(f"{overlap_text}{separator}{chunks[i]}")
        chunks = overlapped

    return [c.strip() for c in chunks if c.strip()]


def estimate_tokens(text: str) -> int:
    """Estimate token count (rough: ~4 chars per token for English)."""
    return max(1, len(text) // 4)
