# Scripts

Run from the repo root with `.\\.venv\\Scripts\\python.exe <script>.py`.

- `fetch_corpus.py` — Phase 1: snapshot the five allowlisted pages and write `data/processed/pages.jsonl`.
- `build_chunks.py` — Phase 2: parse snapshots and write `data/processed/chunks.jsonl` (`--show N` prints sample chunks).
- `inspect_chunks.py` — Phase 2: filter chunks (`--page`, `--type`, `--section`, `--grep`, `--full`).
- `inspect_corpus.py`, `inspect_dom.py`, `inspect_text.py` — development helpers for checking source coverage and DOM structure.
- `build_index.py`, `query.py`, `eval.py` — Phases 3+.
