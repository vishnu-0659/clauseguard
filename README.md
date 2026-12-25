# ClauseGuard

**Multi-document contract contradiction & trap hunter — built on [Stateful Swarms](https://github.com/dl1683/irys-stateful-swarms).**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-emerald.svg)](https://clauseguard-dun-five.vercel.app)
[![License: MIT](https://img.shields.io/badge/License-MIT-indigo.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](pyproject.toml)
[![Built on Stateful Swarms](https://img.shields.io/badge/Architecture-Stateful%20Swarms-rose.svg)](https://github.com/dl1683/irys-stateful-swarms)

**Live App:** [clauseguard-dun-five.vercel.app](https://clauseguard-dun-five.vercel.app) · **Repo:** [github.com/vishnu-0659/clauseguard](https://github.com/vishnu-0659/clauseguard)

> Most AI contract tools re-read every PDF on every question and miss contradictions buried across separate files. **ClauseGuard** reads your documents **once** into a persistent, typed, provenance-tracked **Blackboard**, runs an explicit cross-document verification sweep, deterministically verifies verbatim quotes against source docs, decays confidence on contradicted clauses, cuts follow-up token usage by **~74–82%**, and drafts your ready-to-send pushback email.

Built for **IRYS Presents Prove & Build — Challenge 02 (`Build & Contribute`)**.

---

## Why This Exists

People rarely sign just *one* document. They sign **Offer Letter + NDA + Employee Handbook**, **Rental Lease + House Rules Addendum**, or **SaaS Terms + Privacy Policy + DPA**.

The nastiest traps hide **between** files:
- Offer Letter promises **30-day notice + buyout**; Handbook mandates **90 days** (and overrides the Offer Letter).
- Offer Letter contracts with **Indian Pvt. Ltd.**; NDA contracts with **Singapore Pte. Ltd.** under SIAC arbitration.
- SaaS ToS says **"you retain 100% ownership"**; Privacy Policy §6 grants an **irrevocable AI model-training license**; DPA bans independent reuse.

## Architecture (Built on `dl1683/irys-stateful-swarms`)

ClauseGuard mirrors the typed blackboard pattern from `ant-irys` (`strategy`, `observation`, `calculation`, `analysis`, `gap`, `signals`, verbatim `source` provenance, `supports[]` / `contradicts[]`) and adds **three production hardening layers**:
1. **Explicit Cross-Document Verification Pass** (`Iter 2`) — directly addresses the near-miss verification gap documented in the `irys-stateful-swarms` failure analysis.
2. **Zero-LLM Quote Verification** — programmatically checks every extracted quote against source text and tags each finding `✓ Quote Verified`, `~ Partial`, or `! Check Source`.
3. **Gap-Triggered Targeted Retrieval** (`Iter 3`) — if a follow-up asks about a clause absent from the selected subgraph (e.g., `return-or-destroy`), pulls only compact ±200-char clause windows and caches them onto the blackboard instead of re-reading full PDFs.

```mermaid
flowchart LR
    D["Docs (1–6 PDF/TXT/MD)"] --> I0["Iter 0: seed_planner<br/>Strategy + Signals"]
    I0 --> I1["Iter 1: Parallel Extractors<br/>Read ONCE → Grounded Observations"]
    I1 --> BB[("Persistent Typed Blackboard<br/>Provenance + Confidence")]
    BB --> I2["Iter 2: cross_doc_verifier<br/>Contradictions + Entity Mismatches<br/>+ Confidence Decay + Quote Check"]
    I2 --> BB
    BB --> Q["Iter 3: Subgraph Q&A<br/>+ Gap-Triggered Snippet Fetch"]
    BB --> N["Negotiation Email & Redlines<br/>Cited to exact clauses"]
    BB --> E["Export: JSON / Markdown"]
```

### Key Features
- **4-Iteration Stateful Swarm** (`app/swarm.py`) powered by **Gemini Flash** (`gemini-3.5-flash-lite`) with automatic **Groq** (`openai/gpt-oss-120b` → `qwen/qwen3.8-27b`) fallback and hardened JSON auto-repair.
- **Zero-LLM Verbatim Quote Check** (`verify_quotes`) — catches paraphrased or hallucinated quotes transparently right on every card.
- **Serverless Cold-Start Resilience** — client snapshot rehydration prevents `404 Session not found` across Vercel Lambda recycles; JSON/Markdown exports also work client-side.
- **Quota & Privacy Hygiene** — per-IP rate limiting + 1-hour live sample TTL cache (with `Re-run Fresh`), **4 MB total upload cap**, truncation warnings past `28,000` chars/doc, and **zero disk/database storage** (in-memory only).
- **3 One-Click Sample Packs** — Startup Offer + NDA + Handbook, Indian Rental Lease + Addendum, and AI SaaS ToS + Privacy Policy + DPA.
- **Transparent Demo Mode** — if no API key is set locally, sample packs replay clearly labeled `demo_trace` traces through the real typed Blackboard state machine.

---

## Verified Live Benchmark (`scripts/benchmark.py`)

Measured head-to-head on **3 real public legal PDFs** (coherent employment + NDA bundle, 9 pages, `4,961` raw tokens: `pepperdine_offer.pdf` + `gov_uk_nda.pdf` + `douglas_nda.pdf`) using `gemini-3.5-flash-lite`:

| Metric | Stateless Re-Read | **ClauseGuard Stateful Blackboard** | Difference |
| --- | ---: | ---: | ---: |
| **One-time ingest** (24 typed entries, 2 conflicts, 14 crit/high) | — | `13,725` tok (**$0.00269**) | Pay once |
| **Auto quote verification** (zero-LLM check) | — | **`14/23` exact verbatim** (rest flagged `partial`/`check`) | Transparent proof |
| **Follow-up #1** (gov. law, duration, return-or-destroy) | `5,010` tok (`2.93s`) | **`1,328` tok (`3.35s`, 9 cites)** | **−73.5% tokens** |
| **Follow-up #2** (liability, IP assignment, template blanks) | `5,117` tok (`3.35s`) | **`1,344` tok (`2.00s`, 10 cites)** | **−73.7% tokens** |
| **Combined follow-ups (Q1 + Q2)** | **`10,127` tok** | **`2,672` tok** | **−73.6% tokens** |

*(A separate 13-page bundle totaling `7,737` raw tokens measured **−82.4%** follow-up tokens: `2,647` vs `15,049`.)*

### Honest 3-Way Comparison (Same 3 Real PDFs, Same 2 Prompts)

| Dimension | ChatGPT (Stateless) | Irys One (`Thorough`) | **ClauseGuard (Open-Source MIT)** |
| --- | --- | --- | --- |
| **Access / Cost** | Subscription | `$299/mo` (proprietary Legal OS) | **Free / self-host · ~$0.0027/audit** |
| **Initial Audit Speed** | Fast prose | `0:42` (`Sources (23)`) | **~13.6s (`24` typed entries)** |
| **Follow-Up Token Cost** | Full re-read every turn | Proprietary (no meter) | **−71.2% to −73.6% measured** (`1.4s`) |
| **All 5 Core Conflicts** *(gov. law, duration, return/destroy, entity mismatch, IP/fees/blanks)* | Caught | Caught (deepest granular sweep) | **Caught** |
| **Auto Quote Verification** | Raw citation quirks | Right panel showed `0 facts` (UI bug) | **`19/23` auto-verified (`19/19` Iter 1 exact)** |
| **Drop-in Redlines + Pushback Email** | Good redlines | Conceptual guidance only | **Drop-in clauses + 1-click 7-pt email** |
| **Exportable Audit Artifact** | Copy/paste chat | Workspace only | **Typed Blackboard JSON + Markdown** |

*Credit where due:* Irys One (`Thorough`) caught finer secondary subclauses (e.g. `§6(a)` embodiments, `§4` reverse engineering, `cl. 5` compelled-disclosure notice) — ClauseGuard focuses on transparent, ultra-cheap, auditable statefulness anyone can fork and run locally.

### Reproduce It Yourself

```powershell
# 3 built-in sample packs
python scripts/benchmark.py

# Explicit coherent PDF bundle
python scripts/benchmark.py --files path/to/offer.pdf path/to/nda1.pdf path/to/nda2.pdf --label "Offer + NDAs"
```

*Honest note: on tiny 1-page docs (~1k tokens), initial blackboard build costs more than a single stateless query. On real multi-page bundles (5k–50k+ tokens), follow-up savings scale to 74–90%+ and cumulative tokens break even within 2–4 questions.*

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

### Run Tests (7/7 Passing)

```powershell
uv pip install pytest
uv run pytest -v
```

### Deploy on Vercel

This repo ships with `api/index.py` and `vercel.json` pre-configured for Vercel Python serverless.
1. Import this repo in Vercel.
2. Add `GEMINI_API_KEY` (and optionally `GROQ_API_KEY`) in **Project Settings → Environment Variables**. *(Also accepts `GEMINI_KEY` / `GROQ_KEY` aliases.)*
3. Deploy.

---

## Environment Variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` *(or `GEMINI_KEY`)* | For live mode | — | Free key from [Google AI Studio](https://aistudio.google.com/apikey) |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID |
| `GROQ_API_KEY` *(or `GROQ_KEY`)* | Fallback | — | Free key from [Groq Console](https://console.groq.com/keys) |
| `GROQ_MODEL` | No | `openai/gpt-oss-120b` | Groq fallback model ID |
| `IRYS_API_KEY` | Optional | — | Optional future Irys API hook |

---

## Credits & Attribution

- Architecture directly inspired by **[dl1683/irys-stateful-swarms](https://github.com/dl1683/irys-stateful-swarms)** (MIT License, © 2026 Devansh) — specifically the typed blackboard entry model, pre-read signal planning, provenance tracking, and near-miss verification insights.
- Disclaimer: *ClauseGuard is an informational AI audit tool, not legal advice.*

## License

[MIT](LICENSE) © 2026 Vishnu (`vishnu-0659`)
