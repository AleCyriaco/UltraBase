"""Document text extraction from various file formats."""

import io

import httpx
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader


async def extract_text(content: bytes, filename: str, source_type: str) -> str:
    """Extract text from a document based on its type.

    Args:
        content: Raw file bytes
        filename: Original filename
        source_type: One of 'pdf', 'docx', 'html', 'text', 'url'

    Returns:
        Extracted plain text
    """
    if source_type == "pdf":
        return _extract_pdf(content)
    elif source_type == "docx":
        return _extract_docx(content)
    elif source_type == "html":
        return _extract_html(content)
    elif source_type == "url":
        return await _extract_url(content.decode("utf-8"))
    elif source_type == "text":
        return content.decode("utf-8")
    else:
        raise ValueError(f"Unsupported source type: {source_type}")


def _extract_pdf(content: bytes) -> str:
    """Extract text from a PDF file."""
    reader = PdfReader(io.BytesIO(content))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


def _extract_docx(content: bytes) -> str:
    """Extract text from a DOCX file."""
    doc = DocxDocument(io.BytesIO(content))
    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            paragraphs.append(text)
    return "\n\n".join(paragraphs)


def _extract_html(content: bytes) -> str:
    """Extract text from HTML content."""
    soup = BeautifulSoup(content, "lxml")
    # Remove script and style elements
    for element in soup(["script", "style", "nav", "footer", "header"]):
        element.decompose()
    text = soup.get_text(separator="\n")
    # Clean up whitespace
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


async def _extract_url(url: str) -> str:
    """Fetch and extract text from a URL."""
    async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
        response = await client.get(url)
        response.raise_for_status()
        return _extract_html(response.content)


def detect_type(filename: str) -> str:
    """Detect source type from filename extension."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    type_map = {
        "pdf": "pdf",
        "docx": "docx",
        "doc": "docx",
        "html": "html",
        "htm": "html",
        "txt": "text",
        "md": "text",
        "csv": "text",
        "json": "text",
    }
    return type_map.get(ext, "text")
