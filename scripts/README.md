# Scripts

Run from the repo root with `.\\.venv\\Scripts\\python.exe <script>.py`.

- `fetch_corpus.py` — Phase 1: snapshot the five allowlisted pages and write `data/processed/pages.jsonl`.
- `build_chunks.py` — Phase 2: parse snapshots and write `data/processed/chunks.jsonl` (`--show N` prints sample chunks).
- `inspect_chunks.py` — Phase 2: filter chunks (`--page`, `--type`, `--section`, `--grep`, `--full`).
- `inspect_corpus.py`, `inspect_dom.py`, `inspect_text.py` — development helpers for checking source coverage and DOM structure.
- `build_index.py` — Phase 3: embed chunks with bundled ONNX MiniLM, write committed `vectors.npz` and `index_manifest.json`, run a smoke query (`--force`, `--smoke-query`, `--no-smoke`).
- `smoke_index.py` — Phase 3: run representative queries against the built index.
- `query.py` — Phase 4: debug retrieval for one question (`--top-k`, `--context`).
- `eval_retrieval.py` — Phase 4: measure hit@3 on `eval/golden_qa.jsonl`.
- `smoke_chat.py` — Phase 5: end-to-end `POST /api/chat` checks across facts and every guardrail kind.
- `eval.py` — Phase 7: full-pipeline evaluation of `eval/golden_qa.jsonl` and `eval/guardrails.jsonl`; writes `eval/report.md`. Add `--llm` to exercise Groq.
- `demo.py` — Phase 7: one command that builds the frontend and serves UI + API on a single port (default 8000).
