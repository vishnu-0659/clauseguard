"""Document parsing helpers preserving section/page markers for exact provenance."""

from __future__ import annotations

import io
from pypdf import PdfReader

from app.models import DocumentInput


MAX_CHARS_PER_DOC = 28000  # keeps free-tier LLM requests fast & reliable


def estimate_tokens(text: str) -> int:
    """Fast heuristic (~4 chars per token for English contracts)."""
    return max(1, (len(text) + 3) // 4)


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
        content = content[:MAX_CHARS_PER_DOC] + "\n\n[...truncated at 28,000 chars for fast analysis...]"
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
