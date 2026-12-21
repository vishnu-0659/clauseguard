"""Honest stateless re-read baseline for head-to-head token, latency & cost comparison."""

from __future__ import annotations

from app.llm import generate_text
from app.models import CallMetric, DocumentInput


async def answer_stateless(
    documents: list[DocumentInput],
    question: str,
) -> tuple[str, CallMetric]:
    """Re-read ALL raw documents from scratch for a single question (no persistent blackboard)."""
    corpus = "\n\n---\n\n".join(
        f"### DOCUMENT: {d.name} ({d.doc_type})\n{d.content}" for d in documents
    )
    system_prompt = (
        "You are a careful contract review assistant. Answer the user's question directly using "
        "ONLY the provided documents, citing exact document names and sections."
    )
    user_prompt = f"{corpus}\n\n---\nQUESTION: {question}"
    return await generate_text(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        stage="stateless_baseline_query",
        json_mode=False,
        temperature=0.1,
    )
