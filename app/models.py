"""Typed, provenance-tracked Blackboard schema inspired by dl1683/irys-stateful-swarms.

Mirrors the core concepts of ant-irys:
- Entry types: strategy, observation, calculation, analysis, gap
- Signals: targeted questions created before reading (open -> addressed | expired)
- Source provenance: document, section/page, verbatim evidence quote
- Causal links: supports[], contradicts[], addresses_signals[]
- Confidence decay when a cross-document verifier flags a contradiction
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field

EntryType = Literal["strategy", "observation", "calculation", "analysis", "gap"]
SignalStatus = Literal["open", "addressed", "expired"]
Severity = Literal["critical", "high", "medium", "low", "info"]
QuoteStatus = Literal["verified", "partial", "unverified", "derived"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fmt_section(section: str) -> str:
    """Format section labels cleanly without double prefixes like '§Section 11'."""
    s = (section or "").strip()
    if not s:
        return ""
    low = s.lower()
    if s.startswith("§") or low.startswith(("section", "clause", "page", "entire", "header", "annex", "article", "recital", "part", "targeted")):
        return s
    return f"§{s}"


class DocumentInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    doc_type: str = Field(default="contract", max_length=60)
    truncated: bool = False


class SourceRef(BaseModel):
    document: str
    section: str = ""
    evidence: str = ""


class WorkerMeta(BaseModel):
    worker_id: str
    role: str
    iteration: int
    timestamp: str = Field(default_factory=utc_now_iso)


class BlackboardEntry(BaseModel):
    id: str
    type: EntryType
    category: str = "general"  # e.g. compensation, notice_period, ip, entity, contradiction, trap
    title: str = ""
    content: str
    severity: Severity = "info"
    source: SourceRef | None = None
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    original_confidence: float | None = None
    supports: list[str] = Field(default_factory=list)
    contradicts: list[str] = Field(default_factory=list)
    addresses_signals: list[str] = Field(default_factory=list)
    quote_status: QuoteStatus = "derived"
    quote_match_score: float = Field(default=0.0, ge=0.0, le=1.0)
    recommended_redline: str = ""
    plain_impact: str = ""
    created_by: WorkerMeta


class Signal(BaseModel):
    id: str
    type: Literal["question"] = "question"
    content: str
    priority: Literal["high", "medium", "low"] = "high"
    status: SignalStatus = "open"
    resolved_by: list[str] = Field(default_factory=list)


class IterationSnapshot(BaseModel):
    iteration: int
    label: str
    entries_count: int
    signals_open: int
    signals_addressed: int
    summary: str


class CallMetric(BaseModel):
    stage: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int
    est_cost_usd: float


class FollowUpRecord(BaseModel):
    question: str
    answer: str
    cited_entry_ids: list[str] = Field(default_factory=list)
    stateful_tokens: int
    stateful_latency_ms: int
    stateful_cost_usd: float
    stateless_est_tokens: int
    stateless_actual_tokens: int | None = None
    stateless_actual_cost_usd: float | None = None
    stateless_answer: str | None = None
    stateless_latency_ms: int | None = None
    mode: Literal["live", "demo_trace"] = "live"


class BlackboardState(BaseModel):
    session_id: str
    title: str
    created_at: str = Field(default_factory=utc_now_iso)
    mode: Literal["live", "demo_trace"] = "live"
    cached_from: str | None = None
    provider_summary: str = ""
    documents: list[dict] = Field(default_factory=list)  # name, chars, est_tokens, doc_type, truncated
    raw_corpus_tokens: int = 0
    entries: list[BlackboardEntry] = Field(default_factory=list)
    signals: list[Signal] = Field(default_factory=list)
    snapshots: list[IterationSnapshot] = Field(default_factory=list)
    metrics: list[CallMetric] = Field(default_factory=list)
    action_metrics: list[CallMetric] = Field(default_factory=list)  # negotiation email etc., kept separate from ingest
    follow_ups: list[FollowUpRecord] = Field(default_factory=list)
    executive_brief: dict | None = None
    negotiation_email: dict | None = None
    summary: dict = Field(default_factory=dict)

    _entry_seq: int = 0
    _signal_seq: int = 0

    def next_entry_id(self) -> str:
        # Derive next ID from existing entries so clones/cold-start rehydrations never collide
        max_num = self._entry_seq
        for e in self.entries:
            if e.id.startswith("e") and e.id[1:].isdigit():
                max_num = max(max_num, int(e.id[1:]))
        self._entry_seq = max_num + 1
        return f"e{self._entry_seq}"

    def next_signal_id(self) -> str:
        max_num = self._signal_seq
        for s in self.signals:
            if s.id.startswith("s") and s.id[1:].isdigit():
                max_num = max(max_num, int(s.id[1:]))
        self._signal_seq = max_num + 1
        return f"s{self._signal_seq}"

    def add_entry(self, entry: BlackboardEntry) -> BlackboardEntry:
        self.entries.append(entry)
        return entry

    def add_signal(self, content: str, priority: Literal["high", "medium", "low"] = "high") -> Signal:
        sig = Signal(id=self.next_signal_id(), content=content, priority=priority)
        self.signals.append(sig)
        return sig

    def apply_contradiction_decay(self, entry_ids: list[str], factor: float = 0.72, linked_id: str = "") -> None:
        """Reduce confidence on entries contradicted by later cross-document verification."""
        id_set = set(entry_ids)
        for entry in self.entries:
            if entry.id in id_set:
                if entry.original_confidence is None:
                    entry.original_confidence = entry.confidence
                entry.confidence = round(max(0.15, entry.confidence * factor), 2)
                if linked_id and linked_id not in entry.contradicts:
                    entry.contradicts.append(linked_id)

    def resolve_signal(self, signal_id: str, entry_id: str) -> None:
        for sig in self.signals:
            if sig.id == signal_id:
                sig.status = "addressed"
                if entry_id not in sig.resolved_by:
                    sig.resolved_by.append(entry_id)

    def snapshot(self, iteration: int, label: str, summary: str) -> IterationSnapshot:
        snap = IterationSnapshot(
            iteration=iteration,
            label=label,
            entries_count=len(self.entries),
            signals_open=sum(1 for s in self.signals if s.status == "open"),
            signals_addressed=sum(1 for s in self.signals if s.status == "addressed"),
            summary=summary,
        )
        self.snapshots.append(snap)
        return snap

    def compact_context(self, max_chars: int = 18000) -> str:
        """Serialize structured blackboard state for cross-document verification."""
        lines: list[str] = [f"# BLACKBOARD STATE: {self.title}"]
        lines.append(f"Documents: {', '.join(d['name'] for d in self.documents)}")
        lines.append("\n## Signals")
        for s in self.signals:
            lines.append(f"- [{s.id}] ({s.priority}, {s.status}) {s.content}")
        lines.append("\n## Entries")
        for e in self.entries:
            src = ""
            if e.source:
                sec = fmt_section(e.source.section)
                src = f" | src={e.source.document}{(' ' + sec) if sec else ''}"
                if e.source.evidence:
                    quote = e.source.evidence[:200].replace("\n", " ")
                    src += f' "{quote}"'
            links = ""
            if e.supports:
                links += f" | supports={','.join(e.supports)}"
            if e.contradicts:
                links += f" | contradicts={','.join(e.contradicts)}"
            lines.append(
                f"- [{e.id}] ({e.type}/{e.category}, sev={e.severity}, conf={e.confidence:.2f}){src}{links}: {e.content}"
            )
        text = "\n".join(lines)
        return text[:max_chars]

    def relevant_context(self, question: str, top_k: int = 8) -> str:
        """Retrieve a compact, targeted subgraph + 1-hop causal neighbors for cheap Q&A.

        Mirrors stateful-swarm subgraph targeting: instead of dumping the whole blackboard
        or re-reading raw documents, select the highest-scoring entries using stemmed keyword
        and category-topic matching, then pull in their linked supports/contradicts entries.
        """
        import re

        stop = {
            "what", "when", "where", "which", "that", "this", "with", "from", "have", "does",
            "will", "could", "would", "should", "about", "there", "their", "into", "more",
            "after", "before", "much", "many", "they", "them", "your", "exist", "across",
            "between", "exact", "clauses", "align", "signing", "these", "pdfs", "documents",
            "conflicts", "obligations",
        }
        q_tokens = [
            w for w in re.split(r"[^a-z0-9]+", question.lower())
            if len(w) > 2 and w not in stop
        ]
        stems = list(dict.fromkeys(t[:6] if len(t) > 6 else t for t in q_tokens))

        # Map question concepts to canonical blackboard categories for multi-part recall
        topic_cats: set[str] = set()
        q_low = question.lower()
        topic_map = {
            ("return", "destroy", "destruc", "retain", "backup", "copies", "certif", "discard"): "return_destroy",
            ("govern", "law", "jurisdict", "court", "arbitrat", "mediat", "venue"): "jurisdiction",
            ("duration", "indefinit", "perpetu", "expire", "notice", "lock", "term", "years"): "notice_period",
            ("ip", "invent", "ownership", "open-source", "open source", "copyright"): "ip",
            ("liabil", "indemn", "damage", "attorney", "cap", "penalt", "clawback", "bonus", "lookback"): "liability",
            ("entity", "company", "party", "subsidiar", "mismatch"): "entity_mismatch",
            ("preced", "supersed", "integrat", "incorporat", "order", "conflict"): "precedence",
            ("subprocess", "sub-process", "scc", "consent", "objection"): "subprocessor",
            ("audit", "soc 2", "soc2", "inspect"): "audit",
            ("terminat", "convenience", "exit", "cancel", "refund"): "termination",
            ("train", "model", "privacy", "gdpr", "breach", "delet", "incident"): "ai_training",
            ("deposit", "rent", "escalat", "paint", "refund"): "deposit",
        }
        for triggers, cat in topic_map.items():
            if any(tr in q_low for tr in triggers):
                topic_cats.add(cat)

        by_id = {e.id: e for e in self.entries}
        scored: list[tuple[int, BlackboardEntry]] = []
        for e in self.entries:
            if e.type == "strategy":
                continue
            hay = f"{e.title} {e.content} {e.category} {e.source.document if e.source else ''}".lower()
            score = sum(3 if stem in hay else 0 for stem in stems)
            if e.category in topic_cats:
                score += 5
            if e.category in ("contradiction", "entity_mismatch"):
                score += 2
            if e.created_by.iteration == 2:
                score += 1
            if e.severity == "critical":
                score += 1
            scored.append((score, e))
        scored.sort(key=lambda pair: pair[0], reverse=True)

        chosen_ids: list[str] = []
        for _, e in scored[:top_k]:
            if e.id not in chosen_ids:
                chosen_ids.append(e.id)
        # Ensure at least 1 top match per requested topic category if present in blackboard
        for cat in topic_cats:
            for _, e in scored:
                if e.category == cat and e.id not in chosen_ids and len(chosen_ids) < 12:
                    chosen_ids.append(e.id)
                    break
        # 1-hop causal expansion (supports/contradicts) capped at 12 total entries
        for eid in list(chosen_ids):
            entry = by_id.get(eid)
            if not entry:
                continue
            for linked in (entry.supports + entry.contradicts):
                if linked in by_id and linked not in chosen_ids and len(chosen_ids) < 12:
                    chosen_ids.append(linked)

        lines = [f"# BLACKBOARD SUBGRAPH ({len(chosen_ids)}/{len(self.entries)} entries) — {self.title}"]
        for eid in chosen_ids:
            e = by_id[eid]
            sec = fmt_section(e.source.section) if e.source else ""
            src = f"{e.source.document}{(' ' + sec) if sec else ''}" if e.source else ""
            lines.append(
                f"- [{e.id}] ({e.category}/{e.severity}, conf={e.confidence:.2f}, {src}): {e.title} — {e.content}"
            )
        return "\n".join(lines)

    def gap_snippets(
        self,
        question: str,
        documents: list[DocumentInput] | None,
        max_total_chars: int = 2400,
        existing_context: str | None = None,
    ) -> list[dict[str, str]]:
        """Deterministic gap-triggered targeted clause fetch (zero-LLM, pay-once friendly).

        Checks coverage against the *selected subgraph* (existing_context) so any legal term
        absent from what Iter 3 sees gets pulled as a compact ±200-char clause window instead
        of re-reading full PDFs.
        """
        if not documents:
            return []
        import re

        stop = {
            "what", "when", "where", "which", "that", "this", "with", "from", "have", "does",
            "will", "could", "would", "should", "about", "there", "their", "into", "more",
            "after", "before", "much", "many", "they", "them", "your", "exist", "across",
            "between", "exact", "clauses", "align", "signing", "these", "pdfs", "documents",
            "conflicts", "obligations", "ask",
        }
        q_terms = [
            w for w in re.split(r"[^a-z0-9]+", question.lower())
            if len(w) >= 4 and w not in stop
        ]
        stems: list[str] = []
        for t in q_terms:
            stem = t[:6] if len(t) > 6 else t
            if stem not in stems:
                stems.append(stem)
        if not stems:
            return []

        check_text = (
            existing_context
            if existing_context is not None
            else " ".join(f"{e.title} {e.content} {e.source.evidence if e.source else ''}" for e in self.entries)
        ).lower()
        # Fetch snippets for any stem missing from the selected subgraph (even if 1 hit exists in another doc)
        missing_stems = [s for s in stems if check_text.count(s) == 0]
        if not missing_stems:
            return []

        pattern = re.compile(r"(" + "|".join(re.escape(s) for s in missing_stems) + r")\w*", re.I)
        snippets: list[dict[str, str]] = []
        used_chars = 0
        for doc in documents:
            doc_hits = 0
            last_end = -1
            for m in pattern.finditer(doc.content):
                if doc_hits >= 2 or used_chars >= max_total_chars:
                    break
                start = max(0, m.start() - 150)
                end = min(len(doc.content), m.end() + 260)
                if start < last_end:
                    continue
                last_end = end
                chunk = doc.content[start:end].replace("\n", " ").strip()
                snippets.append({"document": doc.name, "term": m.group(0), "excerpt": chunk})
                used_chars += len(chunk)
                doc_hits += 1
        return snippets

    def verify_quotes(self, documents: list[DocumentInput]) -> None:
        """Zero-LLM deterministic check verifying whether cited evidence quotes exist in source docs.

        Handles smart quotes, whitespace, ellipses, and cross-document comparisons split on '≠'/'vs'.
        """
        import re

        def norm(s: str) -> str:
            s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
            s = re.sub(r"[^a-z0-9₹$]+", " ", s)
            return re.sub(r"\s+", " ", s).strip()

        norm_docs = {d.name: norm(d.content) for d in documents}
        all_norm = " ".join(norm_docs.values())

        for e in self.entries:
            if e.type == "strategy" or not e.source or not e.source.evidence.strip():
                e.quote_status = "derived"
                e.quote_match_score = 0.0
                continue

            raw_ev = e.source.evidence.strip()
            # Split cross-document comparison quotes (e.g., "30 days ≠ 90 days") and check each fragment
            parts = [p.strip() for p in re.split(r"\s*(?:≠|!=|\.\.\.|…)\s*", raw_ev) if len(p.strip()) >= 8]
            if not parts:
                parts = [raw_ev]

            hay = norm_docs.get(e.source.document, all_norm)
            if "↔" in e.source.document:
                hay = all_norm

            # 1. Exact normalized substring check
            exact_hits = sum(1 for p in parts if norm(p) and norm(p) in hay)
            if exact_hits == len(parts):
                e.quote_status = "verified"
                e.quote_match_score = 1.0
                continue

            # 2. Token overlap fallback (tolerates PDF hyphenation / minor elisions)
            ev_tokens = [t for t in norm(" ".join(parts)).split() if len(t) >= 3]
            if not ev_tokens:
                e.quote_status = "unverified"
                e.quote_match_score = 0.0
                continue
            hay_set = set(hay.split())
            overlap = sum(1 for t in ev_tokens if t in hay_set) / len(ev_tokens)
            e.quote_match_score = round(overlap, 2)
            if overlap >= 0.85:
                e.quote_status = "verified"
            elif overlap >= 0.55:
                e.quote_status = "partial"
            else:
                e.quote_status = "unverified"

    def compute_totals(self) -> dict:
        ingest_prompt = sum(m.prompt_tokens for m in self.metrics)
        ingest_completion = sum(m.completion_tokens for m in self.metrics)
        ingest_cost = sum(m.est_cost_usd for m in self.metrics)
        ingest_latency = sum(m.latency_ms for m in self.metrics)

        action_tokens = sum(m.total_tokens for m in self.action_metrics)
        action_cost = sum(m.est_cost_usd for m in self.action_metrics)

        followup_stateful_tokens = sum(f.stateful_tokens for f in self.follow_ups)
        followup_stateful_cost = sum(f.stateful_cost_usd for f in self.follow_ups)
        followup_stateless_est = sum(f.stateless_est_tokens for f in self.follow_ups)

        total_stateful_tokens = ingest_prompt + ingest_completion + followup_stateful_tokens
        stateless_ingest_baseline = self.raw_corpus_tokens * 2
        total_stateless_tokens = stateless_ingest_baseline + followup_stateless_est

        followup_savings_pct = (
            round((1 - followup_stateful_tokens / followup_stateless_est) * 100, 1)
            if followup_stateless_est > 0
            else 0.0
        )

        # Counts by type
        by_type: dict[str, int] = {}
        for e in self.entries:
            by_type[e.type] = by_type.get(e.type, 0) + 1

        contradictions = sum(
            1 for e in self.entries
            if e.category in ("contradiction", "entity_mismatch")
            or any(
                e.title.upper().startswith(prefix)
                for prefix in ("CONTRADICTION", "ENTITY MISMATCH", "JURISDICTION CONFLICT", "TRIPLE CONTRADICTION")
            )
        )
        critical_high = sum(1 for e in self.entries if e.severity in ("critical", "high"))

        checked = [e for e in self.entries if e.quote_status != "derived"]
        verified = sum(1 for e in checked if e.quote_status == "verified")
        partial = sum(1 for e in checked if e.quote_status == "partial")

        return {
            "ingest_prompt_tokens": ingest_prompt,
            "ingest_completion_tokens": ingest_completion,
            "ingest_total_tokens": ingest_prompt + ingest_completion,
            "ingest_cost_usd": round(ingest_cost, 6),
            "ingest_latency_ms": ingest_latency,
            "action_tokens": action_tokens,
            "action_cost_usd": round(action_cost, 6),
            "followup_count": len(self.follow_ups),
            "followup_stateful_tokens": followup_stateful_tokens,
            "followup_stateless_tokens_est": followup_stateless_est,
            "followup_savings_pct": followup_savings_pct,
            "followup_stateful_cost_usd": round(followup_stateful_cost, 6),
            "total_stateful_tokens": total_stateful_tokens,
            "total_stateless_tokens_est": total_stateless_tokens,
            "raw_corpus_tokens": self.raw_corpus_tokens,
            "blackboard_entries": len(self.entries),
            "entries_by_type": by_type,
            "signals_total": len(self.signals),
            "signals_addressed": sum(1 for s in self.signals if s.status == "addressed"),
            "contradictions_found": contradictions,
            "critical_high_findings": critical_high,
            "quotes_checked": len(checked),
            "quotes_verified": verified,
            "quotes_partial": partial,
        }


class AnalyzeRequest(BaseModel):
    title: str = Field(default="Contract Pack Analysis", max_length=160)
    documents: list[DocumentInput] = Field(..., min_length=1, max_length=6)
    focus: str = Field(default="Find hidden traps, obligations, dates, fees, and cross-document contradictions.", max_length=500)


class FollowUpRequest(BaseModel):
    session_id: str
    question: str = Field(..., min_length=3, max_length=600)
    run_stateless_comparison: bool = False
    fallback_state: dict | None = None
    fallback_documents: list[DocumentInput] | None = None


class NegotiateRequest(BaseModel):
    session_id: str
    tone: Literal["collaborative", "firm", "concise"] = "collaborative"
    sender_name: str = Field(default="Applicant / Signer", max_length=80)
    fallback_state: dict | None = None
    fallback_documents: list[DocumentInput] | None = None


class ExportRequest(BaseModel):
    state: dict
