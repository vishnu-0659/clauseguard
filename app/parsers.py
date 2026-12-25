"""Document parsing helpers preserving section/page markers for exact provenance."""

from __future__ import annotations

import io
from pypdf import PdfReader

from app.models import DocumentInput


MAX_CHARS_PER_DOC = 120000  # ~30k tokens / ~45 real pages per PDF via chunked swarm workers
DEFAULT_CHUNK_CHARS = 24000
DEFAULT_CHUNK_OVERLAP = 1200


def estimate_tokens(text: str) -> int:
    """Fast heuristic (~4 chars per token for English contracts)."""
    return max(1, (len(text) + 3) // 4)


def chunk_document(
    doc: DocumentInput,
    chunk_size: int = DEFAULT_CHUNK_CHARS,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
    max_chunks: int = 5,
) -> list[tuple[str, str]]:
    """Split a long document on paragraph/page boundaries with overlap.

    Returns list of (part_label, text). Short documents return [('Full Document', content)].
    Mirrors dl1683/irys-stateful-swarms ('Full Document (part 1)', 'part 2', ...).
    """
    text = doc.content
    if len(text) <= chunk_size:
        return [("Full Document", text)]

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n and len(chunks) < max_chunks:
        end = min(n, start + chunk_size)
        if end < n:
            # Prefer breaking cleanly at a paragraph or newline boundary inside the last 20%
            window_start = start + int(chunk_size * 0.78)
            break_at = text.rfind("\n\n", window_start, end)
            if break_at == -1:
                break_at = text.rfind("\n", window_start, end)
            if break_at != -1 and break_at > start:
                end = break_at
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = max(start + 1, end - overlap)

    total = len(chunks)
    return [(f"Part {i}/{total}", c) for i, c in enumerate(chunks, start=1)]


def parse_uploaded_file(filename: str, raw_bytes: bytes) -> DocumentInput:
    """Extract text from PDF, TXT, or Markdown uploads with page/section labels."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages: list[str] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append(f"[Page {idx}]\n{text}")
        content = "\n\n".join(pages).strip()
        if not content:
            raise ValueError(f"Could not extract readable text from PDF '{filename}' (may be scanned images).")
    elif lower.endswith((".txt", ".md", ".csv", ".json")):
        content = raw_bytes.decode("utf-8", errors="replace").strip()
    else:
        raise ValueError(f"Unsupported file type for '{filename}'. Upload PDF, TXT, or MD files.")

    truncated = False
    if len(content) > MAX_CHARS_PER_DOC:
        content = content[:MAX_CHARS_PER_DOC] + "\n\n[...truncated at 120,000 chars...]"
        truncated = True

    return DocumentInput(
        name=filename,
        content=content,
        doc_type=_guess_doc_type(filename),
        truncated=truncated,
    )


def _guess_doc_type(filename: str) -> str:
    lower = filename.lower()
    if "offer" in lower:
        return "offer_letter"
    if "nda" in lower:
        return "nda"
    if "handbook" in lower or "policy" in lower:
        return "policy"
    if "lease" in lower or "rent" in lower:
        return "lease"
    if "privacy" in lower:
        return "privacy_policy"
    if "dpa" in lower:
        return "dpa"
    if "tos" in lower or "terms" in lower:
        return "terms_of_service"
    return "contract"
