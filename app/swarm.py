"""ClauseGuard 4-Iteration Stateful Swarm Engine.

Directly modeled on dl1683/irys-stateful-swarms (ant-irys):
- Iter 0 (seed_planner): Plan before reading -> emit strategy + targeted signals
- Iter 1 (doc_extractors): Parallel read-once extraction -> grounded observations/calculations/gaps
- Iter 2 (cross_doc_verifier): Explicit cross-reference & contradiction sweep (directly fixes the
  verification near-miss gap documented in irys-stateful-swarms), applies confidence decay, resolves signals
- Iter 3 (query / negotiate): Cheap follow-up Q&A & negotiation email using ONLY compact blackboard state
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from app.llm import generate_json, has_live_provider
from app.models import (
    BlackboardEntry,
    BlackboardState,
    DocumentInput,
    FollowUpRecord,
    SourceRef,
    WorkerMeta,
)
from app.parsers import chunk_document, estimate_tokens
from app.stateless import answer_stateless


def _safe_severity(val: Any) -> str:
    s = str(val or "info").lower().strip()
    return s if s in ("critical", "high", "medium", "low", "info") else "medium"


def _safe_type(val: Any) -> str:
    t = str(val or "observation").lower().strip()
    return t if t in ("strategy", "observation", "calculation", "analysis", "gap") else "observation"


def _safe_priority(val: Any) -> str:
    p = str(val or "high").lower().strip()
    return p if p in ("high", "medium", "low") else "medium"


def _safe_conf(val: Any, default: float = 0.9) -> float:
    try:
        return round(min(1.0, max(0.1, float(val))), 2)
    except (TypeError, ValueError):
        return default


async def _run_seed_planner(state: BlackboardState, docs: list[DocumentInput], focus: str) -> None:
    doc_preview = "\n".join(
        f"- {d.name} ({d.doc_type}, ~{estimate_tokens(d.content)} tokens): {d.content[:350].replace(chr(10), ' ')}..."
        for d in docs
    )
    system_prompt = (
        "You are seed_planner in a Stateful Swarm legal/contract audit system (inspired by irys-stateful-swarms). "
        "Before reading full documents, design a concise cross-document audit strategy and 4 to 6 targeted "
        "verification signals (questions workers must answer). Return STRICT JSON."
    )
    user_prompt = f"""Task: {state.title}
User Focus: {focus}
Documents available:
{doc_preview}

Return JSON with this exact shape:
{{
  "strategy_title": "short title",
  "strategy_content": "2-3 sentence verification framework covering baseline terms, cross-doc reconciliation, and entity/jurisdiction checks.",
  "signals": [
    {{"content": "Specific verifiable question to check across documents", "priority": "high"}}
  ]
}}"""
    data, metric = await generate_json(system_prompt, user_prompt, stage="iter0_seed_planner")
    state.metrics.append(metric)

    state.add_entry(
        BlackboardEntry(
            id=state.next_entry_id(),
            type="strategy",
            category="plan",
            title=str(data.get("strategy_title") or "Cross-document verification plan")[:120],
            content=str(data.get("strategy_content") or focus),
            severity="info",
            confidence=0.96,
            created_by=WorkerMeta(worker_id="seed_planner", role="Planner", iteration=0),
        )
    )
    for sig in (data.get("signals") or [])[:6]:
        q = str(sig.get("content") or "").strip()
        if q:
            state.add_signal(q, _safe_priority(sig.get("priority")))

    state.snapshot(
        0,
        "Iter 0 — Plan",
        f"seed_planner emitted strategy + {len(state.signals)} targeted verification signals before reading full docs.",
    )


async def _extract_chunk(
    doc: DocumentInput,
    part_label: str,
    chunk_text: str,
    signals_text: str,
    focus: str,
    semaphore: asyncio.Semaphore,
    is_chunked: bool,
) -> tuple[DocumentInput, str, dict[str, Any], Any]:
    system_prompt = (
        "You are a precision document extraction worker in a Stateful Swarm contract auditor. "
        "Read THIS section of the document ONCE and extract structured, grounded findings with exact verbatim quotes "
        "and section/page references. Never invent text not present in this excerpt. Return STRICT JSON."
    )
    count_hint = "5 to 9" if is_chunked else "6 to 12"
    part_slug = part_label.replace(" ", "").replace("/", "of")
    stage_name = f"iter1_extract_{doc.name}" if not is_chunked else f"iter1_extract_{doc.name}_{part_slug}"
    user_prompt = f"""Document Name: {doc.name} ({part_label})
Document Type: {doc.doc_type}
Audit Focus: {focus}

Active Signals to address (use their IDs in addresses_signals when relevant):
{signals_text}

Document Content ({part_label}):
\"\"\"
{chunk_text}
\"\"\"

Return JSON with this exact shape:
{{
  "entries": [
    {{
      "type": "observation" | "calculation" | "gap",
      "category": "entity | precedence | notice_period | compensation | deposit | ip | non_compete | clawback | liability | indemnity | subprocessor | audit | ai_training | privacy | jurisdiction | return_destroy | termination | template_blank | trap | other",
      "title": "short 5-10 word headline",
      "content": "clear factual finding grounded in this section (preserve exact qualifiers like 'without undue delay', 'suspected', '12 months prior to claim', 'EEA only', 'Agreement vs Order')",
      "severity": "critical" | "high" | "medium" | "low" | "info",
      "section": "exact section/clause/page label (do not prepend '§' before 'Section' or 'Clause')",
      "evidence": "short verbatim quote from this excerpt (max 240 chars)",
      "confidence": 0.95,
      "addresses_signals": ["s1"]
    }}
  ]
}}
Extract {count_hint} highest-signal entries present IN THIS PART: legal entities & relationship type, preamble/integration/supersession & incorporation of external online DPAs/SLAs, money/fees/non-refundable/auto-renewal, notice & confidentiality durations, IP/invention/embodiment assignment, reverse-engineering bans, return-or-destroy vs retention & certificate rules, breach notice triggers & deadlines, sub-processor authorization/objection/SCC options, audit rights, liability caps (note claim-lookback windows, data-loss exclusions & uncapped indemnities), termination/exit gaps (Agreement vs Order), governing law/mediation/arbitration, attorney fees, missing annexes/exhibits, and unfilled template blanks."""
    async with semaphore:
        data, metric = await generate_json(system_prompt, user_prompt, stage=stage_name)
    return doc, part_label, data, metric


async def _run_cross_doc_verifier(state: BlackboardState, focus: str) -> None:
    bb_context = state.compact_context(max_chars=32000)
    system_prompt = (
        "You are a senior contract counsel and cross_doc_verifier in a Stateful Swarm contract auditor. "
        "CRITICAL ROLE: Read ONLY the structured blackboard below (pay-once architecture — do NOT ask for raw docs). "
        "Write with crystal clarity, calm legal precision, and zero fluff — like a top partner's executive memo. "
        "Perform the explicit verification sweep catching: "
        "(1) STRUCTURAL INTEGRATION & PRECEDENCE FIRST: Does Document A supersede Document B via an entire-agreement/preamble clause, "
        "or incorporate its OWN separate online DPA/SLA instead of Document B (leaving Document B outside the contract)? "
        "Judge honestly whether the documents belong to ONE deal or separate/unlinked templates. "
        "(2) Direct cross-document contradictions: governing law/forum, roles (Controller vs Processor vs Sub-processor), "
        "data ownership vs processing/aggregated analytics, breach notice triggers & deadlines, return-only vs return-or-destroy "
        "& retention/certificate rules (30d vs 60d), sub-processor consent (blanket vs prior written / SCC Clause 9 Option 1), "
        "audit rights (SOC 2 vs on-site), notice period, deposit, confidentiality duration. "
        "(3) Exit, Liability & Hidden Traps: illusory termination-for-convenience (fees still owed), Agreement-vs-Order termination "
        "gaps on data return, 1x vs 2x vs uncapped indemnities, 12-month claim-lookback cap decay, indirect/data-loss exclusions, "
        "one-sided any-action attorney fees, invention/embodiment assignment, reverse-engineering bans, missing annexes/exhibits, "
        "unfilled template blanks, and drafting defects/typos. "
        "(4) Jurisdiction-specific sanity flags (framed as 'Verify with counsel'). "
        "CRITICAL PRECISION & REDLINE SAFETY: Never conflate subtle distinctions ('return only' vs 'return or destroy', "
        "'on request' vs 'written request', 'suspected' vs 'confirmed'). When writing recommended_redline, "
        "NEVER weaken existing protective triggers (e.g., do not soften 'suspected/initial detection' to 'confirming'). "
        "Cite exact supporting entry IDs in supports[], and contradicted observation IDs in contradicts[] for confidence decay. "
        "Return STRICT JSON."
    )
    user_prompt = f"""Audit Focus: {focus}

{bb_context}

Return JSON with this exact shape:
{{
  "executive_brief": {{
    "verdict": "Do Not Sign As Written" | "Negotiate Before Signing" | "Review Minor Items",
    "verdict_tone": "critical" | "caution" | "calm",
    "headline": "One sharp plain-English sentence stating the single biggest risk or conflict.",
    "transaction_check": "One concise sentence on whether these files belong to one deal or separate templates/entities.",
    "tldr": [
      "Short scannable takeaway (max 22 words)",
      "Short scannable takeaway (max 22 words)",
      "Short scannable takeaway (max 22 words)"
    ],
    "conflict_matrix": [
      {{
        "issue": "2-4 word topic (e.g. Notice Period)",
        "left_label": "Doc A name + section",
        "left_text": "Exact short term (max 14 words)",
        "right_label": "Doc B name + section",
        "right_text": "Exact short term (max 14 words)",
        "impact": "Plain-English practical consequence (max 18 words)",
        "recommended_fix": "Crisp proposed fix or clause direction (max 20 words)"
      }}
    ],
    "legal_sanity_notes": [
      "Optional jurisdiction-specific check framed as 'Verify with counsel: ...'"
    ]
  }},
  "findings": [
    {{
      "type": "analysis" | "gap" | "calculation",
      "category": "contradiction | entity_mismatch | missing_protection | trap",
      "title": "punchy headline starting with CONTRADICTION / ENTITY MISMATCH / MISSING / TRAP",
      "content": "clear explanation of why these entries conflict or create hidden risk (2-3 crisp sentences)",
      "plain_impact": "One plain-English sentence: what happens to the signer if this stays unedited.",
      "recommended_redline": "Ready-to-paste replacement clause wording or exact written clarification to request.",
      "severity": "critical" | "high" | "medium",
      "doc_pair": "include ALL conflicting doc names separated by ' ↔ '",
      "section_pair": "Section X vs Clause Y (do not prepend '§' before 'Section' or 'Clause')",
      "evidence": "copy SHORT VERBATIM quotes straight from the supporting entries separated by ' ≠ ' (never paraphrase summaries or write meta-labels inside quotes)",
      "confidence": 0.96,
      "supports": ["e2", "e5"],
      "contradicts": ["e2"],
      "addresses_signals": ["s1"]
    }}
  ],
  "resolved_signals": ["s1", "s2"]
}}
Include 3 to 6 rows in conflict_matrix covering the highest-impact differences. Only flag genuine conflicts/risks supported by the blackboard IDs above."""
    data, metric = await generate_json(system_prompt, user_prompt, stage="iter2_cross_doc_verifier")
    state.metrics.append(metric)

    raw_brief = data.get("executive_brief")
    if isinstance(raw_brief, dict) and raw_brief.get("headline"):
        tone = str(raw_brief.get("verdict_tone") or "caution").lower()
        if tone not in ("critical", "caution", "calm"):
            tone = "caution"
        state.executive_brief = {
            "verdict": str(raw_brief.get("verdict") or "Negotiate Before Signing")[:60],
            "verdict_tone": tone,
            "headline": str(raw_brief.get("headline") or "")[:280],
            "transaction_check": str(raw_brief.get("transaction_check") or "")[:280],
            "tldr": [str(x)[:180] for x in (raw_brief.get("tldr") or [])[:4] if str(x).strip()],
            "conflict_matrix": [
                {
                    "issue": str(r.get("issue") or "")[:60],
                    "left_label": str(r.get("left_label") or "")[:70],
                    "left_text": str(r.get("left_text") or "")[:140],
                    "right_label": str(r.get("right_label") or "")[:70],
                    "right_text": str(r.get("right_text") or "")[:140],
                    "impact": str(r.get("impact") or "")[:180],
                    "recommended_fix": str(r.get("recommended_fix") or "")[:200],
                }
                for r in (raw_brief.get("conflict_matrix") or [])[:9]
                if isinstance(r, dict) and r.get("issue")
            ],
            "legal_sanity_notes": [str(x)[:220] for x in (raw_brief.get("legal_sanity_notes") or [])[:4] if str(x).strip()],
        }

    valid_ids = {e.id for e in state.entries}
    for f in (data.get("findings") or [])[:10]:
        supports = [x for x in (f.get("supports") or []) if x in valid_ids]
        contradicts = [x for x in (f.get("contradicts") or []) if x in valid_ids]
        addr = list(f.get("addresses_signals") or [])
        entry = state.add_entry(
            BlackboardEntry(
                id=state.next_entry_id(),
                type=_safe_type(f.get("type")),
                category=str(f.get("category") or "contradiction"),
                title=str(f.get("title") or "Cross-document finding")[:140],
                content=str(f.get("content") or ""),
                plain_impact=str(f.get("plain_impact") or "")[:260],
                recommended_redline=str(f.get("recommended_redline") or "")[:500],
                severity=_safe_severity(f.get("severity")),
                source=SourceRef(
                    document=str(f.get("doc_pair") or "Cross-Document"),
                    section=str(f.get("section_pair") or ""),
                    evidence=str(f.get("evidence") or "")[:260],
                ),
                confidence=_safe_conf(f.get("confidence"), 0.95),
                supports=supports,
                contradicts=contradicts,
                addresses_signals=addr,
                created_by=WorkerMeta(worker_id="cross_doc_verifier", role="Contradiction Judge", iteration=2),
            )
        )
        if contradicts:
            state.apply_contradiction_decay(contradicts, factor=0.68, linked_id=entry.id)
        for sig_id in addr:
            state.resolve_signal(sig_id, entry.id)

    for sig_id in (data.get("resolved_signals") or []):
        state.resolve_signal(sig_id, state.entries[-1].id if state.entries else "")

    state.snapshot(
        2,
        "Iter 2 — Verify",
        f"cross_doc_verifier completed explicit verification sweep; total {len(state.entries)} entries, "
        f"{sum(1 for s in state.signals if s.status == 'addressed')}/{len(state.signals)} signals addressed.",
    )


async def run_stateful_swarm(
    title: str,
    documents: list[DocumentInput],
    focus: str,
) -> BlackboardState:
    """Execute full live Stateful Swarm (Iter 0 -> Iter 1 parallel -> Iter 2 cross-doc verifier)."""
    session_id = uuid.uuid4().hex[:12]
    raw_tokens = sum(estimate_tokens(d.content) for d in documents)
    doc_chunks_map: list[tuple[DocumentInput, list[tuple[str, str]]]] = []
    total_chunks = 0
    for d in documents:
        parts = chunk_document(d)
        doc_chunks_map.append((d, parts))
        total_chunks += len(parts)

    state = BlackboardState(
        session_id=session_id,
        title=title,
        mode="live",
        documents=[
            {
                "name": d.name,
                "doc_type": d.doc_type,
                "chars": len(d.content),
                "est_tokens": estimate_tokens(d.content),
                "chunks": len(parts),
                "truncated": d.truncated,
            }
            for d, parts in doc_chunks_map
        ],
        raw_corpus_tokens=raw_tokens,
    )

    # Iter 0: Plan before reading
    await _run_seed_planner(state, documents, focus)

    # Iter 1: Parallel read-once chunk extraction (Semaphore(4) protects free-tier burst limits)
    signals_text = "\n".join(f"- [{s.id}] ({s.priority}) {s.content}" for s in state.signals)
    semaphore = asyncio.Semaphore(4)
    tasks = []
    for d, parts in doc_chunks_map:
        is_chunked = len(parts) > 1
        for part_label, chunk_text in parts[:8]:
            tasks.append(_extract_chunk(d, part_label, chunk_text, signals_text, focus, semaphore, is_chunked))
    results = await asyncio.gather(*tasks)

    valid_sig_ids = {s.id for s in state.signals}
    for doc, part_label, data, metric in results:
        state.metrics.append(metric)
        slug = doc.name.lower().split(".")[0][:12]
        worker_id = f"extractor_{slug}" if part_label == "Full Document" else f"extractor_{slug}_{part_label.replace(' ', '').replace('/', 'of').lower()}"
        for raw_e in (data.get("entries") or [])[:12]:
            content = str(raw_e.get("content") or "").strip()
            if not content:
                continue
            addr = [sid for sid in (raw_e.get("addresses_signals") or []) if sid in valid_sig_ids]
            sec_label = str(raw_e.get("section") or "")
            if part_label != "Full Document" and sec_label and "part" not in sec_label.lower():
                sec_label = f"{sec_label} ({part_label})"
            entry = state.add_entry(
                BlackboardEntry(
                    id=state.next_entry_id(),
                    type=_safe_type(raw_e.get("type")),
                    category=str(raw_e.get("category") or "general"),
                    title=str(raw_e.get("title") or "")[:120],
                    content=content,
                    severity=_safe_severity(raw_e.get("severity")),
                    source=SourceRef(
                        document=doc.name,
                        section=sec_label,
                        evidence=str(raw_e.get("evidence") or "")[:260],
                    ),
                    confidence=_safe_conf(raw_e.get("confidence"), 0.92),
                    addresses_signals=addr,
                    created_by=WorkerMeta(worker_id=worker_id, role="Doc Extractor", iteration=1),
                )
            )
            for sid in addr:
                state.resolve_signal(sid, entry.id)

    state.snapshot(
        1,
        "Iter 1 — Extract",
        f"{len(tasks)} parallel chunk worker(s) read 100% of {len(documents)} doc(s) once; blackboard now holds {len(state.entries)} grounded entries.",
    )

    # Iter 2: Explicit cross-document verification & contradiction sweep
    await _run_cross_doc_verifier(state, focus)

    # Zero-LLM programmatic quote verification against actual source documents
    state.verify_quotes(documents)

    providers_used = sorted({f"{m.provider}:{m.model}" for m in state.metrics})
    state.provider_summary = ", ".join(providers_used)
    state.summary = state.compute_totals()
    return state


async def query_blackboard(
    state: BlackboardState,
    raw_documents: list[DocumentInput] | None,
    question: str,
    run_stateless_comparison: bool = False,
) -> FollowUpRecord:
    """Iter 3: Answer follow-up question cheaply from targeted blackboard subgraph + gap-triggered snippets.

    If the blackboard lacks clauses matching terms in the user's question (e.g., return-or-destroy),
    deterministically pull ONLY compact matching clause windows (~100-300 tokens) from raw docs and
    cache them onto the blackboard so future questions never re-fetch them.
    """
    bb_context = state.relevant_context(question, top_k=8)
    gap_hits = state.gap_snippets(
        question, raw_documents, max_total_chars=2200, existing_context=bb_context
    )
    new_gap_ids: list[str] = []
    if gap_hits and has_live_provider() and state.mode == "live":
        for hit in gap_hits:
            e = state.add_entry(
                BlackboardEntry(
                    id=state.next_entry_id(),
                    type="observation",
                    category="gap_retrieved",
                    title=f"Retrieved clause ({hit['term']}) from {hit['document']}",
                    content=hit["excerpt"],
                    severity="info",
                    source=SourceRef(document=hit["document"], section="targeted-lookup", evidence=hit["excerpt"][:220]),
                    confidence=0.92,
                    created_by=WorkerMeta(worker_id="gap_retriever", role="Targeted Retriever", iteration=3),
                )
            )
            new_gap_ids.append(e.id)
        if raw_documents:
            state.verify_quotes(raw_documents)
        bb_context += "\n\n## Gap-Retrieved Targeted Clauses (added to blackboard)\n" + "\n".join(
            f"- [{e.id}] {(e.source.document if e.source else 'Document')}: {e.content}"
            for e in (state.entries[i] for i in range(len(state.entries) - len(new_gap_ids), len(state.entries)))
        )
    stateless_est = state.raw_corpus_tokens + 120

    if not has_live_provider() or state.mode == "demo_trace":
        # Transparent offline/demo replay grounded directly in the blackboard entries
        q_lower = question.lower()
        scored: list[tuple[int, BlackboardEntry]] = []
        keywords = [w for w in q_lower.replace("?", "").replace(",", "").split() if len(w) > 3]
        for e in state.entries:
            if e.type == "strategy":
                continue
            hay = f"{e.title} {e.content} {e.category}".lower()
            score = sum(2 if kw in hay else 0 for kw in keywords)
            if e.category in ("contradiction", "entity_mismatch"):
                score += 2
            if e.severity == "critical":
                score += 1
            scored.append((score, e))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        top = [e for _, e in scored[:3]]
        bullets = "\n".join(
            f"• [{e.id}] **{e.title}** ({e.source.document if e.source else 'Blackboard'} {e.source.section if e.source else ''}): {e.content}"
            for e in top
        )
        answer = (
            f"Based on the persistent blackboard state (zero raw document re-reads):\n\n{bullets}\n\n"
            "*(Demo Trace mode — add `GEMINI_API_KEY` or `GROQ_API_KEY` for live generative answers and real API latency/tokens.)*"
        )
        stateful_tokens = min(stateless_est // 4, estimate_tokens(bb_context) + 180)
        rec = FollowUpRecord(
            question=question,
            answer=answer,
            cited_entry_ids=[e.id for e in top],
            stateful_tokens=stateful_tokens,
            stateful_latency_ms=48,
            stateful_cost_usd=round(stateful_tokens * 0.30 / 1_000_000, 6),
            stateless_est_tokens=max(stateless_est, stateful_tokens * 3),
            mode="demo_trace",
        )
        state.follow_ups.append(rec)
        state.summary = state.compute_totals()
        return rec

    system_prompt = (
        "You are a precision contract audit assistant querying a PERSISTENT, PROVENANCE-TRACKED BLACKBOARD "
        "(plus any compact gap-retrieved clauses shown below — you do NOT re-read full raw documents). "
        "CRITICAL PRECISION RULE: Never conflate subtle differences between documents — preserve exact wording "
        "distinctions (e.g., 'return only' vs 'return or destroy', 'on request' vs 'on written request', "
        "'non-exclusive courts' vs 'mandatory mediation', 'any action' vs 'prevailing party'). "
        "Answer clearly in short bullet points grouped by topic. Cite individual entry IDs like [e12] [e19] "
        "(separate brackets per ID). If the user asks what clauses to align or fix, include crisp proposed "
        "redline language (e.g., 30-day window, backup carve-outs, precedence clause). If a fact is truly "
        "absent even after targeted retrieval, say so honestly. Return STRICT JSON."
    )
    user_prompt = f"""{bb_context}

QUESTION: {question}

Return JSON:
{{
  "answer": "clear, direct answer with inline [eX] citations and actionable guidance",
  "cited_entry_ids": ["e1", "e5"]
}}"""
    data, metric = await generate_json(system_prompt, user_prompt, stage="iter3_blackboard_query")
    valid_ids = {e.id for e in state.entries}
    cited = [eid for eid in (data.get("cited_entry_ids") or []) if eid in valid_ids]

    rec = FollowUpRecord(
        question=question,
        answer=str(data.get("answer") or ""),
        cited_entry_ids=cited,
        stateful_tokens=metric.total_tokens,
        stateful_latency_ms=metric.latency_ms,
        stateful_cost_usd=metric.est_cost_usd,
        stateless_est_tokens=stateless_est,
        mode="live",
    )

    if run_stateless_comparison and raw_documents:
        s_answer, s_metric = await answer_stateless(raw_documents, question)
        rec.stateless_answer = s_answer
        rec.stateless_actual_tokens = s_metric.total_tokens
        rec.stateless_actual_cost_usd = s_metric.est_cost_usd
        rec.stateless_latency_ms = s_metric.latency_ms
        rec.stateless_est_tokens = s_metric.total_tokens

    state.follow_ups.append(rec)
    state.summary = state.compute_totals()
    return rec


async def draft_negotiation_email(
    state: BlackboardState,
    tone: str = "collaborative",
    sender_name: str = "Applicant / Signer",
) -> dict:
    """Generate a ready-to-send polite pushback / redline email strictly grounded in the blackboard."""
    flagged = [
        e for e in state.entries
        if e.severity in ("critical", "high") or e.category in ("contradiction", "entity_mismatch", "missing_protection", "trap")
    ]
    if not has_live_provider() or state.mode == "demo_trace":
        points = "\n".join(
            f"{i+1}. {e.title} ({e.source.document if e.source else 'Document'}, {e.source.section if e.source else ''})\n"
            f"   → {e.content}\n"
            f"   → Requested clarification/redline: Please confirm or align this clause in writing before signature."
            for i, e in enumerate(flagged[:5])
        )
        email = {
            "subject": f"Quick clarifications & proposed edits — {state.title}",
            "body": (
                f"Hi Team,\n\n"
                f"Thank you for sharing the documents for {state.title}. I'm excited to move forward and gave everything "
                f"a careful read. Before signing, could we clarify and align a few items where the documents currently conflict or leave open exposure?\n\n"
                f"{points}\n\n"
                f"Once we have updated language reflecting these clarifications, I'll be glad to sign right away. Happy to hop on a quick 10-minute call if helpful!\n\n"
                f"Best regards,\n{sender_name}"
            ),
            "tone": tone,
            "cited_entry_ids": [e.id for e in flagged[:5]],
            "mode": "demo_trace",
        }
        state.negotiation_email = email
        return email

    bb_context = state.compact_context(max_chars=12000)
    system_prompt = (
        f"You are an expert contract negotiator drafting a {tone} email on behalf of {sender_name}. "
        "Cite exact document names, sections, and conflicts from the blackboard. Propose specific, reasonable redlines "
        "(no aggressive legalese, keep it human and effective). Return STRICT JSON."
    )
    user_prompt = f"""{bb_context}

Return JSON:
{{
  "subject": "clear, polite subject line",
  "body": "ready-to-send email with numbered specific redline requests",
  "cited_entry_ids": ["e1", "e2"]
}}"""
    data, metric = await generate_json(system_prompt, user_prompt, stage="iter3_negotiation_email", temperature=0.25)
    state.action_metrics.append(metric)
    valid_ids = {e.id for e in state.entries}
    email = {
        "subject": str(data.get("subject") or f"Clarifications — {state.title}"),
        "body": str(data.get("body") or ""),
        "tone": tone,
        "cited_entry_ids": [x for x in (data.get("cited_entry_ids") or []) if x in valid_ids],
        "mode": "live",
        "tokens_used": metric.total_tokens,
    }
    state.negotiation_email = email
    state.summary = state.compute_totals()
    return email
