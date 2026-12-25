"""ClauseGuard FastAPI server (v2.0).

Features:
- 4-iteration Stateful Swarm multi-document audits with zero-LLM quote verification
- Zero-404 serverless resilience (rehydrates blackboard from client snapshot on cold starts)
- Lightweight per-IP rate limiting + 1-hour live sample TTL cache to protect free-tier quotas
- 4.0 MB total upload cap matching Vercel's 4.5 MB edge payload ceiling
- Follow-up Q&A with targeted subgraph retrieval + optional live Stateless baseline comparison
- Ready-to-send negotiation/redline email drafting & JSON/Markdown export
"""

from __future__ import annotations

import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

from app.llm import configured_providers, has_live_provider  # noqa: E402
from app.models import (  # noqa: E402
    AnalyzeRequest,
    BlackboardState,
    DocumentInput,
    FollowUpRequest,
    NegotiateRequest,
    utc_now_iso,
)
from app.parsers import parse_uploaded_file  # noqa: E402
from app.samples import build_demo_trace, get_sample_pack, list_sample_summaries  # noqa: E402
from app.swarm import draft_negotiation_email, query_blackboard, run_stateful_swarm  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"

app = FastAPI(
    title="ClauseGuard API",
    description="Multi-document contract contradiction & trap hunter built on Stateful Swarms.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# In-memory blackboard store (LRU-capped at 60 sessions)
SESSIONS: dict[str, tuple[BlackboardState, list[DocumentInput]]] = {}
MAX_SESSIONS = 60

# 1-hour live sample cache so viral traffic doesn't drain free-tier API quotas
LIVE_SAMPLE_CACHE: dict[str, tuple[float, BlackboardState, list[DocumentInput], list[str]]] = {}
SAMPLE_CACHE_TTL_SEC = 3600

# Lightweight sliding-window per-IP rate limiter (8 fresh live audits / 10 min)
RATE_BUCKETS: dict[str, deque[float]] = {}
RATE_LIMIT_MAX = 8
RATE_LIMIT_WINDOW_SEC = 600
MAX_TOTAL_UPLOAD_BYTES = 4 * 1024 * 1024  # 4.0 MB (under Vercel's 4.5 MB edge cap)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(request: Request) -> None:
    ip = _client_ip(request)
    now = time.monotonic()
    bucket = RATE_BUCKETS.setdefault(ip, deque())
    while bucket and now - bucket[0] > RATE_LIMIT_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail="Rate limit reached (8 fresh live audits per 10 minutes per IP). Please wait a few minutes or try a cached sample pack.",
        )
    bucket.append(now)


def _save_session(state: BlackboardState, docs: list[DocumentInput]) -> None:
    if len(SESSIONS) >= MAX_SESSIONS:
        oldest_key = next(iter(SESSIONS))
        SESSIONS.pop(oldest_key, None)
    SESSIONS[state.session_id] = (state, docs)


def _get_session(session_id: str) -> tuple[BlackboardState, list[DocumentInput]]:
    found = SESSIONS.get(session_id)
    if not found:
        raise HTTPException(
            status_code=404,
            detail="Session not found (expired on cold start). Please re-run the analysis.",
        )
    return found


def _resolve_session(
    session_id: str,
    fallback_state: dict | None = None,
    fallback_documents: list[DocumentInput] | None = None,
) -> tuple[BlackboardState, list[DocumentInput]]:
    """Lookup session in memory, transparently rehydrating from client snapshot after serverless cold starts."""
    found = SESSIONS.get(session_id)
    if found:
        return found
    if fallback_state:
        try:
            state = BlackboardState.model_validate(fallback_state)
            docs = list(fallback_documents or [])
            _save_session(state, docs)
            return state, docs
        except Exception:
            pass
    raise HTTPException(
        status_code=404,
        detail="Session not found (expired on cold start). Please re-run the analysis.",
    )


@app.get("/")
async def index() -> FileResponse:
    html_path = STATIC_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="UI file static/index.html not found.")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "app": "ClauseGuard",
        "version": "0.2.0",
        "live_mode_available": has_live_provider(),
        "providers": configured_providers(),
        "active_sessions": len(SESSIONS),
        "cached_samples": list(LIVE_SAMPLE_CACHE.keys()),
    }


@app.get("/api/samples")
async def samples() -> dict[str, Any]:
    return {"samples": list_sample_summaries(), "live_mode_available": has_live_provider()}


@app.post("/api/analyze/sample/{sample_id}")
async def analyze_sample(
    sample_id: str,
    request: Request,
    force_demo: bool = False,
    force_fresh: bool = False,
) -> dict[str, Any]:
    pack = get_sample_pack(sample_id)
    if not pack:
        raise HTTPException(status_code=404, detail=f"Unknown sample pack '{sample_id}'.")

    docs = [DocumentInput(**d) for d in pack["documents"]]

    if force_demo or not has_live_provider():
        state = build_demo_trace(sample_id, session_id=uuid.uuid4().hex[:12])
        _save_session(state, docs)
        return {
            "state": state.model_dump(),
            "suggested_questions": pack["suggested_questions"],
            "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
        }

    # Serve recent real live sample run from TTL cache unless force_fresh is requested
    cached = LIVE_SAMPLE_CACHE.get(sample_id)
    if cached and not force_fresh and (time.monotonic() - cached[0] < SAMPLE_CACHE_TTL_SEC):
        _, c_state, c_docs, c_qs = cached
        cloned = BlackboardState.model_validate(c_state.model_dump())
        cloned.session_id = uuid.uuid4().hex[:12]
        _save_session(cloned, c_docs)
        return {
            "state": cloned.model_dump(),
            "suggested_questions": c_qs,
            "documents_preview": [{"name": d.name, "content": d.content} for d in c_docs],
        }

    # Enforce per-IP rate limit only on fresh live LLM calls
    try:
        _check_rate_limit(request)
    except HTTPException:
        if cached:
            _, c_state, c_docs, c_qs = cached
            cloned = BlackboardState.model_validate(c_state.model_dump())
            cloned.session_id = uuid.uuid4().hex[:12]
            _save_session(cloned, c_docs)
            return {
                "state": cloned.model_dump(),
                "suggested_questions": c_qs,
                "documents_preview": [{"name": d.name, "content": d.content} for d in c_docs],
            }
        raise

    try:
        state = await run_stateful_swarm(
            title=pack["title"],
            documents=docs,
            focus=pack["focus"],
        )
        state.cached_from = utc_now_iso()
        LIVE_SAMPLE_CACHE[sample_id] = (time.monotonic(), state, docs, pack["suggested_questions"])
        cloned = BlackboardState.model_validate(state.model_dump())
        _save_session(cloned, docs)
        return {
            "state": cloned.model_dump(),
            "suggested_questions": pack["suggested_questions"],
            "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
        }
    except Exception as exc:
        state = build_demo_trace(sample_id, session_id=uuid.uuid4().hex[:12])
        state.provider_summary = f"Demo Trace fallback (live error: {str(exc)[:100]})"
        _save_session(state, docs)
        return {
            "state": state.model_dump(),
            "suggested_questions": pack["suggested_questions"],
            "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
        }


@app.post("/api/analyze")
async def analyze_json(req: AnalyzeRequest, request: Request) -> dict[str, Any]:
    if not has_live_provider():
        raise HTTPException(
            status_code=400,
            detail="Live analysis of custom documents requires GEMINI_API_KEY or GROQ_API_KEY in your .env file. Try a 1-click Sample Pack for instant Demo Trace mode!",
        )
    _check_rate_limit(request)
    try:
        state = await run_stateful_swarm(title=req.title, documents=req.documents, focus=req.focus)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Swarm execution failed: {exc}") from exc

    _save_session(state, req.documents)
    return {
        "state": state.model_dump(),
        "suggested_questions": [
            "What are the top 3 deal-breaker risks I should push back on first?",
            "List every cross-document contradiction found with exact section quotes.",
            "What hidden financial penalties or exit costs apply here?",
        ],
        "documents_preview": [{"name": d.name, "content": d.content} for d in req.documents],
    }


@app.post("/api/analyze/upload")
async def analyze_upload(
    request: Request,
    files: list[UploadFile] = File(...),
    title: str = Form("Uploaded Contract Pack"),
    focus: str = Form("Find hidden traps, obligations, dates, fees, and cross-document contradictions."),
) -> dict[str, Any]:
    if not has_live_provider():
        raise HTTPException(
            status_code=400,
            detail="Live analysis of uploaded files requires GEMINI_API_KEY or GROQ_API_KEY in your .env file.",
        )
    if not files or len(files) > 6:
        raise HTTPException(status_code=400, detail="Please upload between 1 and 6 documents (PDF, TXT, or MD).")

    total_bytes = 0
    docs: list[DocumentInput] = []
    for f in files:
        raw = await f.read()
        total_bytes += len(raw)
        if total_bytes > MAX_TOTAL_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Total upload size exceeds 4 MB limit (Vercel serverless ceiling). Upload smaller/compressed PDFs or fewer files.",
            )
        try:
            docs.append(parse_uploaded_file(f.filename or "document.txt", raw))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    _check_rate_limit(request)
    try:
        state = await run_stateful_swarm(title=title, documents=docs, focus=focus)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Swarm execution failed: {exc}") from exc

    _save_session(state, docs)
    return {
        "state": state.model_dump(),
        "suggested_questions": [
            "What are the top 3 deal-breaker risks I should push back on first?",
            "List every cross-document contradiction found with exact section quotes.",
            "What hidden financial penalties or exit costs apply here?",
        ],
        "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
    }


@app.get("/api/session/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    state, _ = _get_session(session_id)
    state.summary = state.compute_totals()
    return {"state": state.model_dump()}


@app.post("/api/followup")
async def followup(req: FollowUpRequest) -> dict[str, Any]:
    state, docs = _resolve_session(req.session_id, req.fallback_state, req.fallback_documents)
    try:
        rec = await query_blackboard(
            state=state,
            raw_documents=docs,
            question=req.question,
            run_stateless_comparison=req.run_stateless_comparison and has_live_provider() and state.mode == "live",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Follow-up query failed: {exc}") from exc
    return {"record": rec.model_dump(), "summary": state.summary, "entries": [e.model_dump() for e in state.entries]}


@app.post("/api/negotiate")
async def negotiate(req: NegotiateRequest) -> dict[str, Any]:
    state, _ = _resolve_session(req.session_id, req.fallback_state, req.fallback_documents)
    try:
        email = await draft_negotiation_email(state=state, tone=req.tone, sender_name=req.sender_name)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Drafting failed: {exc}") from exc
    return {"email": email, "summary": state.summary}


@app.get("/api/export/{session_id}/json")
async def export_json(session_id: str) -> JSONResponse:
    state, _ = _get_session(session_id)
    state.summary = state.compute_totals()
    return JSONResponse(
        content=state.model_dump(),
        headers={"Content-Disposition": f'attachment; filename="clauseguard_blackboard_{session_id}.json"'},
    )


@app.get("/api/export/{session_id}/markdown")
async def export_markdown(session_id: str) -> PlainTextResponse:
    state, _ = _get_session(session_id)
    s = state.compute_totals()
    lines = [
        f"# ClauseGuard Audit Report — {state.title}",
        "",
        f"- **Mode:** `{state.mode}` ({state.provider_summary})",
        f"- **Documents:** {', '.join(d['name'] for d in state.documents)}",
        f"- **Blackboard Entries:** {s['blackboard_entries']} ({s['contradictions_found']} contradictions/mismatches, {s['critical_high_findings']} critical/high findings)",
        f"- **Quotes Verified (zero-LLM check):** {s['quotes_verified']}/{s['quotes_checked']}",
        f"- **Signals Addressed:** {s['signals_addressed']}/{s['signals_total']}",
        f"- **Total Tokens (Ingest):** {s['ingest_total_tokens']:,} (~${s['ingest_cost_usd']:.5f})",
        "",
        "## Signals Tracked",
    ]
    for sig in state.signals:
        lines.append(f"- **[{sig.id}]** ({sig.status}) {sig.content}")
    lines.append("\n## Cross-Document Findings & Risks")
    for e in state.entries:
        if e.type == "strategy":
            continue
        qtag = f", quote={e.quote_status}" if e.quote_status != "derived" else ""
        lines.append(f"\n### [{e.id}] {e.title or e.type.title()} (`{e.severity.upper()}`, conf `{e.confidence:.2f}`{qtag})")
        if e.original_confidence is not None:
            lines.append(f"*Confidence decayed from `{e.original_confidence:.2f}` → `{e.confidence:.2f}` due to contradiction.*")
        lines.append(e.content)
        if e.source:
            lines.append(f"- **Source:** `{e.source.document}` ({e.source.section})")
            if e.source.evidence:
                lines.append(f'> "{e.source.evidence}"')
        if e.supports:
            lines.append(f"- **Supports:** {', '.join(e.supports)}")
        if e.contradicts:
            lines.append(f"- **Contradicts:** {', '.join(e.contradicts)}")

    if state.negotiation_email:
        lines.extend([
            "\n## Draft Negotiation Email",
            f"**Subject:** {state.negotiation_email.get('subject', '')}",
            "",
            state.negotiation_email.get("body", ""),
        ])

    lines.append("\n---\n*Generated by ClauseGuard — Built on Stateful Swarms (`dl1683/irys-stateful-swarms`).*")
    return PlainTextResponse(
        content="\n".join(lines),
        headers={"Content-Disposition": f'attachment; filename="clauseguard_report_{session_id}.md"'},
    )
