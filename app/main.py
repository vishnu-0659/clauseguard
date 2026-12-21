"""ClauseGuard FastAPI server.

Serves the interactive single-page web UI and REST API for:
- Running 4-iteration Stateful Swarm multi-document audits
- One-click sample packs (live when API key set, transparent demo_trace otherwise)
- Follow-up Q&A against the persistent blackboard (with optional live Stateless baseline run)
- Ready-to-send negotiation/redline email drafting
- JSON (irys-stateful-swarms style) & Markdown report export
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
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
)
from app.parsers import parse_uploaded_file  # noqa: E402
from app.samples import build_demo_trace, get_sample_pack, list_sample_summaries  # noqa: E402
from app.swarm import draft_negotiation_email, query_blackboard, run_stateful_swarm  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"

app = FastAPI(
    title="ClauseGuard API",
    description="Multi-document contract contradiction & trap hunter built on Stateful Swarms.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# In-memory blackboard store (LRU-capped at 60 sessions for safety)
SESSIONS: dict[str, tuple[BlackboardState, list[DocumentInput]]] = {}
MAX_SESSIONS = 60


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
            detail="Session not found (may have expired on server restart). Please re-run the analysis.",
        )
    return found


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
        "version": "0.1.0",
        "live_mode_available": has_live_provider(),
        "providers": configured_providers(),
        "active_sessions": len(SESSIONS),
    }


@app.get("/api/samples")
async def samples() -> dict[str, Any]:
    return {"samples": list_sample_summaries(), "live_mode_available": has_live_provider()}


@app.post("/api/analyze/sample/{sample_id}")
async def analyze_sample(sample_id: str, force_demo: bool = False) -> dict[str, Any]:
    pack = get_sample_pack(sample_id)
    if not pack:
        raise HTTPException(status_code=404, detail=f"Unknown sample pack '{sample_id}'.")

    docs = [DocumentInput(**d) for d in pack["documents"]]
    if has_live_provider() and not force_demo:
        try:
            state = await run_stateful_swarm(
                title=pack["title"],
                documents=docs,
                focus=pack["focus"],
            )
            _save_session(state, docs)
            return {
                "state": state.model_dump(),
                "suggested_questions": pack["suggested_questions"],
                "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
            }
        except Exception as exc:
            # Fall back transparently to demo_trace if free-tier rate limit hits
            state = build_demo_trace(sample_id, session_id=uuid.uuid4().hex[:12])
            state.provider_summary = f"Demo Trace fallback (live error: {str(exc)[:100]})"
            _save_session(state, docs)
            return {
                "state": state.model_dump(),
                "suggested_questions": pack["suggested_questions"],
                "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
            }

    state = build_demo_trace(sample_id, session_id=uuid.uuid4().hex[:12])
    _save_session(state, docs)
    return {
        "state": state.model_dump(),
        "suggested_questions": pack["suggested_questions"],
        "documents_preview": [{"name": d.name, "content": d.content} for d in docs],
    }


@app.post("/api/analyze")
async def analyze_json(req: AnalyzeRequest) -> dict[str, Any]:
    if not has_live_provider():
        raise HTTPException(
            status_code=400,
            detail="Live analysis of custom documents requires GEMINI_API_KEY or GROQ_API_KEY in your .env file. Try a 1-click Sample Pack for instant Demo Trace mode!",
        )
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

    docs: list[DocumentInput] = []
    for f in files:
        raw = await f.read()
        if len(raw) > 8 * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"File '{f.filename}' exceeds 8 MB limit.")
        try:
            docs.append(parse_uploaded_file(f.filename or "document.txt", raw))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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
    state, docs = _get_session(req.session_id)
    try:
        rec = await query_blackboard(
            state=state,
            raw_documents=docs,
            question=req.question,
            run_stateless_comparison=req.run_stateless_comparison and has_live_provider() and state.mode == "live",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Follow-up query failed: {exc}") from exc
    return {"record": rec.model_dump(), "summary": state.summary}


@app.post("/api/negotiate")
async def negotiate(req: NegotiateRequest) -> dict[str, Any]:
    state, _ = _get_session(req.session_id)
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
        lines.append(f"\n### [{e.id}] {e.title or e.type.title()} (`{e.severity.upper()}`, conf `{e.confidence:.2f}`)")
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
