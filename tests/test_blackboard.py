"""Unit & API smoke tests for ClauseGuard typed Blackboard & FastAPI endpoints."""

from fastapi.testclient import TestClient

from app.main import app
from app.models import BlackboardEntry, BlackboardState, SourceRef, WorkerMeta
from app.parsers import estimate_tokens, parse_uploaded_file
from app.samples import build_demo_trace, list_sample_summaries

client = TestClient(app)


def test_blackboard_confidence_decay_and_signal_resolution() -> None:
    state = BlackboardState(session_id="test1", title="Test Pack", raw_corpus_tokens=2000)
    sig = state.add_signal("Do notice periods match?", "high")
    e1 = state.add_entry(
        BlackboardEntry(
            id=state.next_entry_id(),
            type="observation",
            category="notice_period",
            title="30 days",
            content="30-day notice",
            source=SourceRef(document="Offer.txt", section="§3", evidence="30 days"),
            confidence=0.95,
            addresses_signals=[sig.id],
            created_by=WorkerMeta(worker_id="w1", role="Extractor", iteration=1),
        )
    )
    e2 = state.add_entry(
        BlackboardEntry(
            id=state.next_entry_id(),
            type="analysis",
            category="contradiction",
            title="30 vs 90 days",
            content="Conflict between Offer and Handbook.",
            severity="critical",
            supports=[e1.id],
            contradicts=[e1.id],
            addresses_signals=[sig.id],
            created_by=WorkerMeta(worker_id="verifier", role="Judge", iteration=2),
        )
    )
    state.apply_contradiction_decay([e1.id], factor=0.70, linked_id=e2.id)
    state.resolve_signal(sig.id, e2.id)

    assert e1.original_confidence == 0.95
    assert e1.confidence < 0.70
    assert e2.id in e1.contradicts
    assert state.signals[0].status == "addressed"
    assert state.compute_totals()["contradictions_found"] == 1


def test_gap_snippets_finds_missing_clauses() -> None:
    from app.models import DocumentInput

    state = BlackboardState(session_id="gap1", title="Gap Test", raw_corpus_tokens=1500)
    docs = [
        DocumentInput(
            name="NDA.txt",
            content="Section 6: Upon request, Recipient shall promptly return or destroy all copies and backups.",
        )
    ]
    hits = state.gap_snippets("What are the return-or-destroy obligations?", docs)
    assert len(hits) >= 1
    assert hits[0]["document"] == "NDA.txt"
    assert "return" in hits[0]["excerpt"].lower() or "destroy" in hits[0]["excerpt"].lower()


def test_chunk_document_splits_long_doc_with_overlap() -> None:
    from app.models import DocumentInput
    from app.parsers import chunk_document

    para = "Section 4.1: Standard contractual clauses and liability terms apply across all orders.\n\n"
    long_doc = DocumentInput(name="MSA.pdf", content=para * 600)
    parts = chunk_document(long_doc, chunk_size=24000, overlap=1200)
    assert len(parts) >= 3
    assert parts[0][0].startswith("Part 1/")
    assert parts[-1][0].endswith(f"/{len(parts)}")
    assert len(parts[0][1]) <= 24000


def test_quote_verification_and_truncation_flag() -> None:
    from app.models import DocumentInput
    from app.parsers import MAX_CHARS_PER_DOC

    doc = DocumentInput(name="Offer.txt", content="Employee shall serve a 30 days' written notice before leaving.")
    state = BlackboardState(session_id="qv1", title="Quote Verify", raw_corpus_tokens=50)
    e_ok = state.add_entry(
        BlackboardEntry(
            id=state.next_entry_id(),
            type="observation",
            category="notice_period",
            title="30 days",
            content="30 days notice",
            source=SourceRef(document="Offer.txt", section="§3", evidence="30 days' written notice"),
            created_by=WorkerMeta(worker_id="w1", role="Extractor", iteration=1),
        )
    )
    e_bad = state.add_entry(
        BlackboardEntry(
            id=state.next_entry_id(),
            type="observation",
            category="trap",
            title="Hallucinated",
            content="Fake clause",
            source=SourceRef(document="Offer.txt", section="§9", evidence="unicorn severance bonus of ten billion"),
            created_by=WorkerMeta(worker_id="w1", role="Extractor", iteration=1),
        )
    )
    state.verify_quotes([doc])
    assert e_ok.quote_status == "verified"
    assert e_bad.quote_status == "unverified"
    totals = state.compute_totals()
    assert totals["quotes_checked"] == 2
    assert totals["quotes_verified"] == 1

    huge = ("clause text " * ((MAX_CHARS_PER_DOC // 10) + 50)).encode("utf-8")
    parsed_huge = parse_uploaded_file("huge.txt", huge)
    assert parsed_huge.truncated is True


def test_cold_start_session_rehydration() -> None:
    r = client.post("/api/analyze/sample/startup-offer?force_demo=true")
    assert r.status_code == 200
    data = r.json()
    state_dump = data["state"]
    docs_preview = data["documents_preview"]

    # Simulate Vercel Lambda cold start (brand-new session_id absent from SESSIONS)
    r_cold = client.post(
        "/api/followup",
        json={
            "session_id": "cold-start-missing-id",
            "question": "What notice period applies?",
            "fallback_state": state_dump,
            "fallback_documents": [{"name": d["name"], "content": d["content"]} for d in docs_preview],
        },
    )
    assert r_cold.status_code == 200
    assert r_cold.json()["record"]["stateful_tokens"] > 0

    # Also verify next_entry_id stays monotonic after model_validate clone (no e1 collision!)
    cloned = BlackboardState.model_validate(state_dump)
    next_id = cloned.next_entry_id()
    existing_ids = {e["id"] for e in state_dump["entries"]}
    assert next_id not in existing_ids

    r_neg = client.post(
        "/api/negotiate",
        json={
            "session_id": "cold-start-neg-id",
            "tone": "concise",
            "sender_name": "Vishnu",
            "fallback_state": state_dump,
        },
    )
    assert r_neg.status_code == 200
    assert "Vishnu" in r_neg.json()["email"]["body"]


def test_all_sample_packs_build_valid_traces() -> None:
    from app.models import fmt_section

    assert fmt_section("Section 11") == "Section 11"
    assert fmt_section("Clause 9") == "Clause 9"
    assert fmt_section("3") == "§3"

    summaries = list_sample_summaries()
    assert len(summaries) == 3
    for s in summaries:
        state = build_demo_trace(s["id"], session_id=f"demo-{s['id']}")
        assert state.mode == "demo_trace"
        assert len(state.snapshots) == 3
        assert state.summary["contradictions_found"] >= 1
        assert state.summary["signals_addressed"] == state.summary["signals_total"]
        assert state.executive_brief is not None
        assert len(state.executive_brief["conflict_matrix"]) >= 2


def test_parse_uploaded_txt_and_reject_bad_ext() -> None:
    doc = parse_uploaded_file("offer_letter.txt", b"Notice period is 30 days.")
    assert doc.doc_type == "offer_letter"
    assert estimate_tokens(doc.content) >= 1
    try:
        parse_uploaded_file("malware.exe", b"nope")
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


def test_api_end_to_end_demo_flow() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["app"] == "ClauseGuard"

    r = client.get("/")
    assert r.status_code == 200
    assert "ClauseGuard" in r.text

    # Force demo trace so CI/tests never spend API quota
    r = client.post("/api/analyze/sample/startup-offer?force_demo=true")
    assert r.status_code == 200
    payload = r.json()
    sid = payload["state"]["session_id"]
    assert payload["state"]["summary"]["contradictions_found"] >= 2

    # Follow-up against persistent blackboard
    r = client.post(
        "/api/followup",
        json={"session_id": sid, "question": "What happens if I resign after 6 months?"},
    )
    assert r.status_code == 200
    assert r.json()["record"]["stateful_tokens"] < r.json()["record"]["stateless_est_tokens"]

    # Negotiation email draft
    r = client.post("/api/negotiate", json={"session_id": sid, "tone": "collaborative", "sender_name": "Vishnu"})
    assert r.status_code == 200
    assert "Vishnu" in r.json()["email"]["body"]

    # Exports
    r_json = client.get(f"/api/export/{sid}/json")
    assert r_json.status_code == 200
    assert r_json.json()["session_id"] == sid

    r_md = client.get(f"/api/export/{sid}/markdown")
    assert r_md.status_code == 200
    assert "ClauseGuard Audit Report" in r_md.text
