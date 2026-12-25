# ClauseGuard

**Multi-document contract contradiction & trap hunter — built on [Stateful Swarms](https://github.com/dl1683/irys-stateful-swarms).**

[![License: MIT](https://img.shields.io/badge/License-MIT-indigo.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](pyproject.toml)
[![Built on Stateful Swarms](https://img.shields.io/badge/Architecture-Stateful%20Swarms-rose.svg)](https://github.com/dl1683/irys-stateful-swarms)

> Most AI contract tools re-read every PDF on every question and miss contradictions buried across separate files. **ClauseGuard** reads your documents **once** into a persistent, typed, provenance-tracked **Blackboard**, runs an explicit cross-document verification sweep, decays confidence on contradicted clauses, cuts follow-up token usage, and drafts your ready-to-send pushback email.

Built for **IRYS Presents Prove & Build — Challenge 02 (`Build & Contribute`)**.

---

## Why This Exists

People rarely sign just *one* document. They sign **Offer Letter + NDA + Employee Handbook**, **Rental Lease + House Rules Addendum**, or **SaaS Terms + Privacy Policy + DPA**.

The nastiest traps hide **between** files:
- Offer Letter promises **30-day notice + buyout**; Handbook mandates **90 days** (and overrides the Offer Letter).
- Offer Letter contracts with **Indian Pvt. Ltd.**; NDA contracts with **Singapore Pte. Ltd.** under SIAC arbitration.
- SaaS ToS says **"you retain 100% ownership"**; Privacy Policy §6 grants an **irrevocable AI model-training license**; DPA bans independent reuse.

## Architecture (Built on `dl1683/irys-stateful-swarms`)

ClauseGuard mirrors the typed blackboard pattern from `ant-irys` (`strategy`, `observation`, `calculation`, `analysis`, `gap`, `signals`, verbatim `source` provenance, `supports[]` / `contradicts[]`) and **explicitly addresses the near-miss verification gap** documented in the `irys-stateful-swarms` failure analysis:

```mermaid
flowchart LR
    D["Docs (1–6 PDF/TXT/MD)"] --> I0["Iter 0: seed_planner<br/>Strategy + Signals"]
    I0 --> I1["Iter 1: Parallel Extractors<br/>Read ONCE → Grounded Observations"]
    I1 --> BB[("Persistent Typed Blackboard<br/>Provenance + Confidence")]
    BB --> I2["Iter 2: cross_doc_verifier<br/>Contradictions + Entity Mismatches<br/>+ Confidence Decay"]
    I2 --> BB
    BB --> Q["Iter 3: Cheap Follow-Up Q&A<br/>(no raw doc re-read!)"]
    BB --> N["Negotiation Email & Redlines<br/>Cited to exact clauses"]
    BB --> E["Export: JSON / Markdown"]
```

### Key Features
- **4-Iteration Stateful Swarm** (`app/swarm.py`) powered by **Gemini Flash** with automatic **Groq** fallback (zero heavy SDKs — fast `httpx` calls).
- **Explicit Cross-Document Verification Pass** — reads **only the structured blackboard** to detect conflicting clauses, entity mismatches, missing protections, and stacked exit costs, applying **confidence decay** to contradicted observations.
- **Provenance Inspector** — click any finding to view verbatim quotes, document/section refs, worker ID, iteration, confidence decay, and clickable `supports` / `contradicts` links.
- **Honest "Pay-Once Proof" Meter** — measures real tokens, latency, and estimated cost for Stateful Blackboard vs. Stateless Re-Read baseline (with an optional live head-to-head Stateless checkbox on every follow-up question).
- **3 One-Click Sample Packs** — Startup Offer + NDA + Handbook, Indian Rental Lease + Addendum, and AI SaaS ToS + Privacy Policy + DPA.
- **Actionable Output** — drafts a ready-to-send collaborative/firm/concise pushback email citing exact clauses.
- **Transparent Demo Mode** — if no API key is set locally, sample packs replay clearly labeled `demo_trace` traces through the real typed Blackboard state machine.

---

## Verified Live Benchmark (`scripts/benchmark.py`)

Measured head-to-head on **3 real public legal PDFs** (13 pages, `7,737` raw tokens: `cleartax_rental.pdf` + `consumer_gov_lease.pdf` + `douglas_nda.pdf`) using `gemini-3.5-flash-lite`:

| Metric | Stateless Re-Read | **ClauseGuard Stateful Blackboard** | Difference |
| --- | ---: | ---: | ---: |
| **One-time ingest** (24 typed entries, 14 critical/high) | — | `16,306` tok (**$0.00296**) | Pay once |
| **Follow-up #1** (governing law, duration, return-or-destroy) | `7,408` tok (`2.32s`) | **`1,133` tok (`1.84s`, 8 cites)** | **−84.7% tokens** |
| **Follow-up #2** (liability, IP assignment, template blanks) | `7,641` tok (`4.29s`) | **`1,514` tok (`2.56s`, 11 cites)** | **−80.2% tokens** |
| **Combined follow-ups (Q1 + Q2)** | `15,049` tok | **`2,647` tok** | **−82.4% tokens** |

*Reproduce it yourself:*
```powershell
python scripts/benchmark.py                          # 3 built-in sample packs
python scripts/benchmark.py --pdf-dir path/to/pdfs   # your own PDF bundle
```
*Honest note: on tiny 1-page docs (~1k tokens), initial blackboard build costs more than 1 query. On real multi-page bundles (7k–50k+ tokens), follow-up savings jump to 80–95%+ and total cumulative tokens break even by question 2–3.*

---

## Quickstart (Local)

```powershell
# 1. Clone and install with uv (or pip)
git clone https://github.com/vishnu-0659/clauseguard.git
cd clauseguard
uv venv
uv pip install -r requirements.txt

# 2. Optional: configure free API keys for live swarm runs
copy .env.example .env
# Edit .env and set GEMINI_API_KEY and/or GROQ_API_KEY

# 3. Run the app
uv run uvicorn app.main:app --reload
# Open http://localhost:8000
```

### Run Tests

```powershell
uv pip install pytest
uv run pytest
```

### Deploy on Vercel

This repo ships with `api/index.py` and `vercel.json` pre-configured for Vercel Python serverless.
1. Import this repo in Vercel.
2. Add `GEMINI_API_KEY` (and optionally `GROQ_API_KEY`) in **Project Settings → Environment Variables**.
3. Deploy.

---

## Environment Variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | For live mode | — | Free key from [Google AI Studio](https://aistudio.google.com/apikey) |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID |
| `GROQ_API_KEY` | Fallback | — | Free key from [Groq Console](https://console.groq.com/keys) |
| `GROQ_MODEL` | No | `openai/gpt-oss-120b` | Groq fallback model ID |
| `IRYS_API_KEY` | Optional | — | Optional Irys Long-Context API hook for benchmarking |

---

## Credits & Attribution

- Architecture directly inspired by **[dl1683/irys-stateful-swarms](https://github.com/dl1683/irys-stateful-swarms)** (MIT License, © 2026 Devansh) — specifically the typed blackboard entry model, pre-read signal planning, provenance tracking, and near-miss verification insights.
- Disclaimer: *ClauseGuard is an informational AI audit tool, not legal advice.*

## License

[MIT](LICENSE) © 2026 Vishnu (`vishnu-0659`)
