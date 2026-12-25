"""Reproducible head-to-head benchmark: ClauseGuard Stateful Blackboard vs. Stateless Re-Read.

Usage:
    uv run python scripts/benchmark.py
    uv run python scripts/benchmark.py --pdf-dir runs/real_test_pdfs
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.llm import has_live_provider  # noqa: E402
from app.models import DocumentInput  # noqa: E402
from app.parsers import parse_uploaded_file  # noqa: E402
from app.samples import get_sample_pack  # noqa: E402
from app.swarm import query_blackboard, run_stateful_swarm  # noqa: E402


async def bench_pack(
    label: str,
    docs: list[DocumentInput],
    focus: str,
    questions: list[str],
) -> dict:
    state = await run_stateful_swarm(title=label, documents=docs, focus=focus)
    s = state.summary
    follow_rows: list[dict] = []
    for q in questions:
        rec = await query_blackboard(
            state=state,
            raw_documents=docs,
            question=q,
            run_stateless_comparison=True,
        )
        pct = (
            round((1 - rec.stateful_tokens / rec.stateless_actual_tokens) * 100, 1)
            if rec.stateless_actual_tokens
            else 0.0
        )
        follow_rows.append(
            {
                "question": q,
                "stateful_tokens": rec.stateful_tokens,
                "stateless_tokens": rec.stateless_actual_tokens,
                "savings_pct": pct,
                "stateful_ms": rec.stateful_latency_ms,
                "stateless_ms": rec.stateless_latency_ms,
                "cited_count": len(rec.cited_entry_ids),
            }
        )

    tot_stf = sum(r["stateful_tokens"] for r in follow_rows)
    tot_stl = sum(r["stateless_tokens"] or 0 for r in follow_rows)
    overall_pct = round((1 - tot_stf / tot_stl) * 100, 1) if tot_stl else 0.0

    return {
        "pack": label,
        "docs": len(docs),
        "raw_corpus_tokens": state.raw_corpus_tokens,
        "provider": state.provider_summary,
        "blackboard_entries": s["blackboard_entries"],
        "contradictions_found": s["contradictions_found"],
        "critical_high": s["critical_high_findings"],
        "quotes_verified": s["quotes_verified"],
        "quotes_checked": s["quotes_checked"],
        "ingest_tokens": s["ingest_total_tokens"],
        "ingest_cost_usd": s["ingest_cost_usd"],
        "followups": follow_rows,
        "followup_stateful_total": tot_stf,
        "followup_stateless_total": tot_stl,
        "followup_savings_pct": overall_pct,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark ClauseGuard vs Stateless baseline.")
    parser.add_argument("--pdf-dir", type=str, default="", help="Optional folder containing PDFs to benchmark")
    parser.add_argument("--files", nargs="+", default=[], help="Explicit list of PDF/TXT paths for a coherent bundle")
    parser.add_argument("--label", type=str, default="Real Multi-PDF Bundle", help="Label for custom bundle")
    parser.add_argument("--out", type=str, default="runs/benchmark_latest.json", help="Output JSON path")
    args = parser.parse_args()

    if not has_live_provider():
        print("ERROR: Set GEMINI_API_KEY or GROQ_API_KEY in .env before running live benchmark.")
        sys.exit(1)

    results: list[dict] = []

    if args.files or args.pdf_dir:
        if args.files:
            files = [Path(p) for p in args.files]
        else:
            files = sorted(Path(args.pdf_dir).glob("*.pdf"))[:3]
        if not files or not all(f.exists() for f in files):
            print(f"Missing files in {files}")
            sys.exit(1)
        docs = [parse_uploaded_file(f.name, f.read_bytes()) for f in files]
        print(f"Benchmarking {len(docs)} PDFs: {[d.name for d in docs]}")
        res = await bench_pack(
            label=args.label,
            docs=docs,
            focus="Find governing law, confidentiality duration, return-or-destroy, IP traps, liability caps, and template blanks.",
            questions=[
                "What conflicts exist between the governing law, confidentiality duration, and return-or-destroy obligations across these PDFs?",
                "What are the top liability, IP assignment, and template-blank risks I should negotiate before signing?",
            ],
        )
        results.append(res)
    else:
        for sid in ("startup-offer", "rental-lease", "saas-tos"):
            pack = get_sample_pack(sid)
            assert pack is not None
            docs = [DocumentInput(**d) for d in pack["documents"]]
            print(f"Benchmarking sample pack: {pack['title']}...")
            res = await bench_pack(
                label=pack["title"],
                docs=docs,
                focus=pack["focus"],
                questions=pack["suggested_questions"][:2],
            )
            results.append(res)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("\n## Benchmark Summary (Live Measured Tokens)")
    print("| Pack | Docs | Raw Tok | Entries | Contradictions | Ingest Cost | Follow-Up Stateful | Follow-Up Stateless | Savings |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in results:
        print(
            f"| {r['pack']} | {r['docs']} | {r['raw_corpus_tokens']:,} | {r['blackboard_entries']} | "
            f"{r['contradictions_found']} | ${r['ingest_cost_usd']:.4f} | {r['followup_stateful_total']:,} | "
            f"{r['followup_stateless_total']:,} | **{r['followup_savings_pct']}%** |"
        )
    print(f"\nSaved JSON report -> {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
