# ClauseGuard Roadmap

## Completed (v2.0)
- [x] Typed Blackboard schema mirroring [dl1683/irys-stateful-swarms](https://github.com/dl1683/irys-stateful-swarms)
- [x] 4-iteration Stateful Swarm (`seed_planner` → parallel extractors → `cross_doc_verifier` → subgraph Q&A + negotiation email)
- [x] Zero-LLM verbatim quote verification (`✓ Quote Verified` / `~ Partial` / `! Check Source`)
- [x] Gap-triggered targeted clause retrieval + 1-hop causal subgraph expansion
- [x] Gemini Flash (`gemini-3.5-flash-lite`) + Groq (`openai/gpt-oss-120b` → `qwen/qwen3.8-27b`) auto-fallback & JSON repair
- [x] Vercel cold-start session rehydration, per-IP rate limiting, 1-hour live sample cache, 4 MB upload cap, truncation warning badge
- [x] OpenGraph / social preview metadata & client-side JSON/Markdown export
- [x] Reproducible live benchmark (`scripts/benchmark.py`) & 7/7 automated tests

## Next Ideas
- [ ] Optional side-by-side comparison vs. Irys Web (`Thorough`) & general chat assistants on identical PDF bundles
- [ ] Force-directed interactive knowledge graph view inside the Provenance Inspector
- [ ] Clause redline diff view (original vs. proposed wording)
- [ ] OCR support for scanned image-only PDFs
