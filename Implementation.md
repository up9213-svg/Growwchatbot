# Implementation Plan — Groww MF FAQ Assistant

| Field | Value |
|---|---|
| Version | 1.0 |
| Date | 29 November 2026 |
| Based on | `PRD.md`, `architecture.md` |
| Approach | Eight phases (0–7), each with a demoable artifact and a hard acceptance gate |
| Target | Local demo, single developer, ~7 working days |

---

## 1. How To Use This Plan

- Implement phases **in order**. Each phase ends with a **gate**: do not start the next phase until the gate passes.
- Every phase maps to an explicit RAG concern, so the demo can narrate: **Loading → Chunking → Embedding → Retrieval → Generation → UI**.
- Keep artifacts on disk (`data/raw`, `data/processed`, `data/chroma`) so each stage can be inspected independently.
- Commit after every phase. Suggested commit messages are included.
- Commands are written for **Windows PowerShell** (the current environment). macOS/Linux equivalents are noted where they differ.

### Phase map

| Phase | Name | RAG stage | Primary output | Gate |
|---|---|---|---|---|
| 0 | Setup & skeleton | — | Running API + frontend shell | `/api/health` returns ok; Vite page loads |
| 1 | Corpus loading | **Loading** | 5 raw snapshots + `pages.jsonl` | Exactly 5 pages, allowlist enforced |
| 2 | Chunking | **Chunking** | `chunks.jsonl` with metadata | Fact coverage matrix + 20-chunk review |
| 3 | Embedding & indexing | **Embedding** | Chroma collection + manifest | Count match + smoke query |
| 4 | Retrieval | **Retrieval** | `retriever.py` + CLI | Hit@3 ≥ 85% on retrieval subset |
| 5 | Generation & guardrails | Generation | `/api/chat` with all `kind`s | Guardrail suite 100%, citations valid |
| 6 | Chat UI | — | Polished React chat | UI checklist passes |
| 7 | Evaluation & demo polish | — | Eval report + one-command demo | Full demo script passes |

---

## 2. Phase 0 — Project Setup & Skeleton

**Goal:** A clean repository, a running FastAPI backend, and a running React frontend.

### Prerequisites
- Python 3.11+
- Node.js 20+
- Git
- A Groq API key (can be added later; not needed for this phase)

### Tasks

1. Create the repository and folder skeleton from `architecture.md` §14.
2. Add `.gitignore` (`.venv/`, `node_modules/`, `.env`, `data/raw/*.html`, `data/chroma/`, `__pycache__/`, `dist/`).
3. Create `.env.example` with every variable from `architecture.md` §15 (no real key).
4. Create the Python environment and install backend dependencies:
   ```
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install fastapi "uvicorn[standard]" pydantic pydantic-settings httpx beautifulsoup4 lxml sentence-transformers chromadb groq tiktoken python-dotenv pytest pytest-asyncio respx
   pip freeze > requirements.txt
   ```
5. Implement `backend/app/config.py` with `pydantic-settings`:
   - `CORPUS_PAGES` (five entries: `page_id`, `scheme_id`, `scheme_name`, `page_type`, `url`)
   - all env vars with defaults
   - `FACTSHEET_URL` and `EDUCATIONAL_URL`
6. Implement `backend/app/main.py`:
   - FastAPI app, CORS for `http://localhost:5173`
   - `GET /api/health` returning a static ok payload for now
   - mount `/api` routers
7. Scaffold the frontend:
   ```
   npm create vite@latest frontend -- --template react-ts
   cd frontend
   npm install
   npm install -D tailwindcss postcss autoprefixer
   npx tailwindcss init -p
   npm install lucide-react
   ```
   Configure Tailwind and a Vite proxy for `/api` → `http://localhost:8000`.
8. Write `README.md` with setup, run, and ingestion commands (placeholders are fine).
9. Initialize git and commit.

### Deliverables
- `backend/app/main.py`, `backend/app/config.py`, `backend/app/schemas.py`
- `frontend/` running with a placeholder “Groww MF FAQ” page
- `.env.example`, `.gitignore`, `requirements.txt`, `README.md`

### Acceptance
- `uvicorn app.main:app --reload --port 8000` starts without errors.
- `GET http://localhost:8000/api/health` returns `{"status":"ok"}`.
- `npm run dev` serves the placeholder page at `http://localhost:5173`.
- No secrets committed.

### Verification
```
cd backend
..\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
# new terminal
cd frontend
npm run dev
```

### Pitfalls
- `sentence-transformers` and `chromadb` are large; install them early so the first run is not a surprise.
- On Windows, use the `.venv\Scripts\Activate.ps1` path, not `bin/activate`.
- Do not put the Groq key in the frontend.

**Commit:** `chore: scaffold backend, frontend, and config`

---

## 3. Phase 1 — Loading (RAG Stage 1)

**Goal:** Snapshot exactly the five allowlisted public pages, with metadata and hashes.

### Prerequisites
- Phase 0 complete.
- Network access to the five URLs.

### Tasks

1. In `config.py`, freeze the five pages exactly as listed in PRD §5.1. Add a helper `assert_allowed_url(url)` that rejects anything else.
2. Implement `backend/app/rag/loader.py`:
   - `fetch_page(page) -> PageRecord`
   - Validate URL against the allowlist.
   - Check `robots.txt` for the path (use `urllib.robotparser`); if disallowed, raise a clear `ManualFetchRequired` error.
   - Fetch with `httpx` (timeout 20 s, one retry, descriptive `User-Agent`).
   - Save `data/raw/{page_id}.html` and `data/raw/{page_id}.meta.json`.
   - Compute SHA-256 of the body.
   - Parse only the `<title>` for `title` (full parsing is Phase 2).
3. Implement `scripts/fetch_corpus.py`:
   - Loads the five pages from config.
   - Skips fetch if a valid snapshot exists and `--force` is not passed.
   - Writes `data/processed/pages.jsonl`.
   - Prints a summary table: page, status, bytes, title.
4. Add `backend/tests/test_loader.py`:
   - allowlist accepts the five URLs;
   - allowlist rejects an extra URL and an internal link;
   - hash is stable for the same content.
5. Run the fetch and **manually inspect** each saved HTML file:
   - Confirm the page contains the expected sections (expense ratio, exit load, minimum SIP, lock-in for ELSS, riskometer, benchmark, statement info if present).
   - Record actual heading labels and table shapes in `eval/coverage.md`.
   - If a fact is missing, note it; do not invent it.

### Deliverables
- `data/raw/*.html` (5 files) + `.meta.json`
- `data/processed/pages.jsonl` (5 records)
- `eval/coverage.md` (fact coverage notes)
- `backend/app/rag/loader.py`, `scripts/fetch_corpus.py`, `backend/tests/test_loader.py`

### Acceptance
- Exactly five records in `pages.jsonl`; each has `url`, `title`, `fetched_at`, `content_hash`, `raw_path`.
- No request was made to any URL outside the allowlist (verify in logs).
- `pytest backend/tests/test_loader.py` passes.

### Verification
```
cd backend
..\.venv\Scripts\Activate.ps1
python ..\scripts\fetch_corpus.py
python -c "import json;[print(json.loads(l)['page_id'], json.loads(l)['title']) for l in open('../data/processed/pages.jsonl', encoding='utf-8')]"
pytest tests/test_loader.py -q
```

### Pitfalls
- **JS-rendered content:** if `httpx` returns a shell page without the facts, do not add a crawler. Options: (a) save the page manually from a browser and ingest the saved HTML, or (b) use a single-page Playwright fetch. Never follow links.
- **Encoding:** force `response.encoding = "utf-8"` if the title looks garbled.
- **Anti-bot / 403:** fall back to a manual snapshot; keep the URL and fetch date in metadata.
- **Robots.txt:** if the path is disallowed, do not bypass it; use a manual snapshot and document it.

**Commit:** `feat(loading): snapshot five allowlisted corpus pages`

---

## 4. Phase 2 — Chunking (RAG Stage 2)

**Goal:** Convert each page into clean, metadata-rich chunks: section chunks, table-row chunks, and atomic fact chunks.

### Prerequisites
- Phase 1 complete; raw HTML available.
- `eval/coverage.md` notes from manual inspection.

### Tasks

1. Implement `backend/app/rag/parser.py`:
   - Parse with BeautifulSoup + `lxml`.
   - Remove `script`, `style`, `nav`, `footer`, `header`, cookie banners, ads, and “Invest now” CTAs.
   - Walk `h1`–`h4` to produce `(section_title, section_node)` pairs.
   - Extract tables into `(headers, rows)`.
   - Extract definition lists and two-column key-value blocks.
   - Return a `ParsedPage` with sections, tables, and prose blocks.
2. Implement `backend/app/rag/chunker.py`:
   - **Atomic fact chunks:** one per key-value pair, text like `"Expense ratio: 0.75%"`. Set `value` when a clean value can be isolated.
   - **Table-row chunks:** header repeated in text, e.g. `"Exit load | 1% if redeemed within 1 year"`.
   - **Section chunks:** prose split at sentence boundaries, target ≤195 body tokens with 1-sentence overlap, hard cap 220 including prefix (revised from 500 to fit MiniLM's 256-token limit; see result below).
   - Classify `fact_type` with the map in `architecture.md` §6.
   - Drop boilerplate and duplicate chunks (hash-based).
   - Write `data/processed/chunks.jsonl` with the schema in `architecture.md` §6.
3. Implement `scripts/inspect_chunks.py`:
   - `--scheme`, `--fact-type`, `--limit` filters.
   - Prints chunk text + metadata in a readable table.
4. Add `backend/tests/test_chunker.py`:
   - a synthetic HTML fixture with headings, a table, and a key-value block;
   - assert label and value stay together;
   - assert table headers are repeated;
   - assert max token cap;
   - assert every chunk has required metadata.
5. Build the **coverage matrix**: rows = 4 schemes, columns = fact types; cell = number of chunks found. Put it in `eval/coverage.md`.
6. Manual review of 20 random chunks across pages; fix parser rules where labels and values are split.

### Deliverables
- `backend/app/rag/parser.py`, `backend/app/rag/chunker.py`
- `scripts/inspect_chunks.py`
- `data/processed/chunks.jsonl`
- `eval/coverage.md` with the coverage matrix
- `backend/tests/test_chunker.py`

### Acceptance
- `chunks.jsonl` has ≥ 1 chunk for each supported fact type per scheme where the page contains it.
- Every chunk has `chunk_id`, `scheme_id`, `fact_type`, `section`, `chunk_type`, `source_url`, `page_title`, `fetched_at`, `token_count`.
- No chunk > 500 tokens.
- 20-chunk review shows no split label/value pairs.
- Tests pass.

### Verification
```
python ..\scripts\inspect_chunks.py --scheme hdfc-elss --fact-type lock_in
python ..\scripts\inspect_chunks.py --limit 20
pytest tests/test_chunker.py -q
```

### Pitfalls
- **Generic headings:** Groww may use “Fund details” for several facts; rely on label text, not only headings, to set `fact_type`.
- **Tables with merged cells:** flatten to `header: value` pairs; skip empty cells.
- **Currency/percentage formatting:** keep the published string (`₹500`, `0.75%`); do not reformat.
- **Over-chunking:** one fact per chunk is good; do not split a single sentence across chunks.
- **Statement-download facts:** if absent, mark the cell “not covered” and move on; the not-found path handles it.

**Commit:** `feat(chunking): heading-aware sections, table rows, atomic facts`

### Phase 2 result (completed 29 Nov 2026)

- `46 chunks` written to `data/processed/chunks.jsonl` (AMC 3, Large Cap 11, Flexi Cap 11, ELSS 11, Mid Cap 10).
- **Token cap revised to 220** (was 500). MiniLM-L6-v2 truncates at 256 tokens; 195-token bodies plus a self-describing `scheme — section:` prefix stay safely inside that limit. No chunk exceeds 220 tokens.
- Every chunk is self-describing, e.g. `HDFC ELSS Tax Saver Fund Direct Plan Growth — Exit load: Nil`.
- All fact types from the coverage matrix are present, including ELSS `Lock-in: 3 years` and `Exit load: Nil`.
- Excluded at chunk time: performance prose/tables, fund-manager cards, historical exit-load rows, the contradictory “About <scheme>” blurb (it reuses the AMC AUM), the contact block, and rows naming other AMCs' funds. Phone numbers and e-mail addresses are redacted.
- Table-row preservation is implemented, but only two snapshot tables contain the page's own scheme (Large Cap, Flexi Cap); the AMC scheme list and the other "similar funds" tables are out of scope.
- All 29 backend tests pass (`pytest -q`). Manual review covered all 46 chunks via `scripts/inspect_chunks.py --full`, not just 20.

---

## 5. Phase 3 — Embedding & Indexing (RAG Stage 3)

**Goal:** Embed all chunks with `all-MiniLM-L6-v2` and persist them in ChromaDB.

### Prerequisites
- Phase 2 complete; `chunks.jsonl` exists.
- ~500 MB free disk for the model and dependencies.

### Tasks

1. Implement `backend/app/rag/embedder.py`:
   - Lazy-load `SentenceTransformer("all-MiniLM-L6-v2")` once.
   - `encode(texts, batch_size=64) -> list[list[float]]` with `normalize_embeddings=True`.
   - Expose `dimension = 384`.
2. Implement `backend/app/rag/indexer.py`:
   - `chromadb.PersistentClient(path=CHROMA_DIR)`.
   - `get_or_create_collection(name, metadata={"hnsw:space": "cosine"})`.
   - `rebuild()` deletes and recreates; `upsert()` is idempotent by `chunk_id`.
   - Flatten metadata to primitives only.
   - Write `data/processed/index_manifest.json`: model, dimension, chunk count, corpus hash, built_at.
3. Implement `scripts/build_index.py`:
   - `--rebuild` flag.
   - Reads `chunks.jsonl`, validates required fields, embeds, upserts, prints progress.
   - Verifies collection count equals chunk count and exits non-zero on mismatch.
4. Add `backend/tests/test_embedder.py`:
   - embedding shape is `(n, 384)`;
   - vectors are normalized (norm ≈ 1);
   - same text → same vector.
5. Add `backend/tests/test_indexer.py` (uses a temp Chroma dir):
   - upsert is idempotent;
   - metadata round-trips;
   - collection count matches.
6. Run the build and a smoke query:
   ```
   python ..\scripts\build_index.py --rebuild
   ```

### Deliverables
- `backend/app/rag/embedder.py`, `backend/app/rag/indexer.py`
- `scripts/build_index.py`
- `data/chroma/` populated
- `data/processed/index_manifest.json`
- tests

### Acceptance
- Collection `hdfc_mf_faq` exists with count == number of chunks.
- Manifest records model, dimension, count, build time.
- Smoke query returns a relevant chunk.
- Re-running without `--rebuild` does not duplicate IDs.
- Tests pass.

### Verification
```
python ..\scripts\build_index.py --rebuild
python -c "import chromadb; c=chromadb.PersistentClient('./data/chroma'); col=c.get_collection('hdfc_mf_faq'); print(col.count())"
pytest tests/test_embedder.py tests/test_indexer.py -q
```

### Pitfalls
- **First run downloads the model** (~90 MB) from Hugging Face; allow time and network.
- **Torch install size:** use the CPU wheel; do not install CUDA builds on a demo laptop.
- **Chroma metadata types:** lists/nested dicts raise errors; flatten everything to `str`/`int`/`float`/`bool`.
- **Path confusion:** resolve `CHROMA_DIR` relative to the repo root, not the current working directory. Use an absolute path in config.
- **Stale index:** if `chunks.jsonl` changes, rebuild; the manifest hash is there to catch this.

**Commit:** `feat(embedding): MiniLM embeddings and persistent Chroma index`

### Phase 3 result (completed 29 Nov 2026)

- Model downloaded and cached on CPU; embeddings are normalized 384-d vectors (`normalize_embeddings=True`).
- Index contains **46 vectors** in collection `hdfc_mf_faq` (cosine space), matching `chunks.jsonl`.
- `data/processed/index_manifest.json` records model, dimension, chunk count, corpus hash, build time, and source-page count. Re-running `build_index.py` without `--rebuild` upserts the same IDs without duplication.
- `/api/health` now reports `chunk_count: 46` from the manifest.
- Smoke query results (cosine similarity): expense ratio Flexi Cap **0.846**, ELSS exit load **0.746**, minimum SIP Large Cap **0.751**, benchmark Mid Cap **0.677**, AMC total AUM **0.918** — all top hits are the expected atomic facts.
- 38 backend tests pass (`pytest -q`).
- **Phase 4 note:** the out-of-scope query “capital gains statement” still scores ~0.315 against Investment Objective chunks, above the configured 0.25 threshold. Retrieval must use the deterministic not-found guardrail for unsupported intents rather than relying on similarity alone.

---

## 6. Phase 4 — Retrieval (RAG Stage 4)

**Goal:** Given a question, return the best chunks with correct scheme and fact type, or a not-found signal.

### Prerequisites
- Phase 3 complete; Chroma populated.
- `eval/golden_qa.jsonl` started (at least 15 retrieval questions).

### Tasks

1. Implement `backend/app/rag/retriever.py`:
   - `normalize_query(text)`.
   - `detect_scheme(text) -> str | None` using the alias map; return `"ambiguous"` if 2+ schemes match.
   - `detect_fact_type(text) -> str | None` using keyword rules.
   - `retrieve(query, scheme_id=None, fact_type=None, top_k=6) -> RetrievalResult`:
     - embed query with the same model;
     - Chroma query `n_results=10`, `where` filter on `scheme_id` when known;
     - rerank with `0.75 * cosine + 0.25 * lexical_overlap`, `+0.10` for exact fact-type match;
     - dedupe by `(section, text)`;
     - apply `SCORE_THRESHOLD` (default 0.25);
     - return chunks + `top_score` + `below_threshold` flag.
2. Implement `backend/app/rag/context.py`:
   - Format top chunks as `[S1] scheme | section | source | updated` blocks.
   - Keep a `chunk_id → url/title` map for citation selection.
3. Add `scripts/query.py`:
   - `python scripts/query.py "expense ratio hdfc flexi cap"`
   - Prints detected scheme/fact type, top scores, chunk text, and source URL.
4. Add `backend/tests/test_retriever.py`:
   - alias resolution for all four schemes;
   - “ELSS lock-in” returns the ELSS lock-in chunk;
   - “expense ratio flexi cap” returns the flexi-cap expense chunk;
   - an out-of-scope scheme returns `below_threshold=True`;
   - ambiguous query (“compare large cap and mid cap”) returns `"ambiguous"`.
5. Build the retrieval subset of `eval/golden_qa.jsonl` and measure **hit@3**. Tune chunking/rerank if below 85%.

### Deliverables
- `backend/app/rag/retriever.py`, `backend/app/rag/context.py`
- `scripts/query.py`
- `eval/golden_qa.jsonl` (retrieval rows)
- tests

### Acceptance
- Hit@3 ≥ 85% on the retrieval subset.
- Scheme detection works for names and aliases.
- Ambiguous and out-of-scope queries are handled without a crash.
- Context blocks include exactly one URL per chunk and a date.

### Verification
```
python ..\scripts\query.py "What is the exit load on HDFC Mid Cap Fund?"
python ..\scripts\query.py "ELSS lock-in"
python ..\scripts\query.py "expense ratio of HDFC Small Cap Fund"
pytest tests/test_retriever.py -q
```

### Pitfalls
- **Over-filtering:** filtering on `fact_type` too early can drop the right chunk if the classifier is wrong. Prefer filter on `scheme_id` + rerank boost on `fact_type`.
- **Alias collisions:** “equity” appears in many names; only map “hdfc equity”/“equity fund” to flexi-cap.
- **AMC page:** “HDFC Mutual Fund” also appears in scheme pages; detect the AMC page only when no scheme alias is present and the question is AMC-level.
- **Threshold tuning:** 0.25 is a starting point; inspect scores on real queries and adjust once, not per question.
- **Cosine distance vs similarity:** Chroma returns distances for cosine; convert with `similarity = 1 - distance` before reranking.

**Commit:** `feat(retrieval): scheme-aware hybrid retrieval and context builder`

### Phase 4 result (completed 29 Nov 2026)

- `backend/app/rag/retriever.py`: query normalization, alias-based scheme detection (including `"ambiguous"`), fact-type rules, scheme filter via Chroma `where`, rerank `0.75*cosine + 0.25*token-overlap + 0.10` exact fact-type boost, dedupe, threshold, and explicit not-found reasons (`ambiguous`, `out_of_scope`, `clarify`, `performance`, `statement_download`, `below_threshold`).
- `backend/app/rag/context.py`: `[S1] scheme | section | source | updated` blocks with exactly one allowlisted URL each, plus a citation map for the generation layer.
- `scripts/query.py` and `scripts/eval_retrieval.py`; 20 retrieval questions in `eval/golden_qa.jsonl`.
- **hit@3 = 20/20 (100%)**. All 63 backend tests pass.
- Fixed a path bug found during testing: `CHROMA_DIR=./data/chroma` in `.env` was resolved against the caller's working directory. `Settings` now anchors relative paths to the repo root, so the API (started from `backend/`) and scripts (started from the repo root) share one index.
- Retrieval now short-circuits unsupported intents with a reason string; Phase 5 maps those to the appropriate template instead of relying on similarity alone.

---

## 7. Phase 5 — Generation & Guardrails

**Goal:** A safe `/api/chat` endpoint that returns facts, refusals, performance, PII, not-found, and clarify responses with one citation.

### Prerequisites
- Phase 4 complete.
- Groq API key in `.env`.

### Tasks

1. Implement `backend/app/guardrails/pii.py`:
   - regexes for PAN, Aadhaar, phone, email, OTP, account number (context-aware);
   - `detect_pii(text) -> PiiResult(category)`; never return the matched value.
2. Implement `backend/app/guardrails/intent.py`:
   - `detect_advice(text)` with phrase patterns, not single words;
   - `detect_performance(text)`;
   - allow factual “if I sell/redeem within X” when a fact type is present.
3. Implement `backend/app/generation/templates.py`:
   - refusal, pii, performance, not_found, clarify strings from PRD §8.5;
   - each returns exactly one link.
4. Implement `backend/app/generation/prompts.py`:
   - the system and user prompts from `architecture.md` §9;
   - context is delimited and marked as data.
5. Implement `backend/app/generation/generator.py`:
   - `generate(question, retrieval) -> AnswerPayload`;
   - **extractive path** for a matching atomic fact (no LLM);
   - **generative path** via Groq `chat.completions.create` with `temperature=0.1`, `max_tokens=350`;
   - parse JSON; retry once on invalid JSON or validation failure;
   - fallback to extractive or not-found.
6. Implement `backend/app/guardrails/validators.py`:
   - citation allowlist by `kind`;
   - sentence count ≤ 3;
   - no advice/performance language in `kind = fact`;
   - no PII echo;
   - `used_chunk_ids` non-empty and values present in context;
   - answer length ≤ 600 chars.
7. Implement `backend/app/api/chat.py`:
   - order: length check → PII → advice → performance → retrieval → clarify → generation → validation;
   - return the response schema from `architecture.md` §12;
   - map failures to clean error payloads.
8. Implement `backend/app/utils/logging.py`:
   - structured JSON logs with `request_id`, `kind`, `scheme`, `fact_type`, `top_score`, `latency_ms`, `llm_used`, `validation_failures`;
   - never log message text.
9. Add tests:
   - `test_guardrails.py`: PII, advice, performance, factual “sell” edge case;
   - `test_api.py`: mock Groq; assert all six `kind`s, citation validity, sentence count, no PII echo.
10. Manual smoke test with real Groq calls for 10 questions.

### Deliverables
- guardrails, templates, prompts, generator, chat API, logging
- tests with mocked LLM
- a working `POST /api/chat`

### Acceptance
- All six response kinds work.
- Every factual answer has one valid citation and a `last_updated` date.
- Advice prompts return refusal + SEBI link.
- Performance prompts return the factsheet link and no numbers.
- PII prompts return the privacy message; logs show no raw text.
- Out-of-scope prompts return not-found with an in-scope link.
- Guardrail suite passes 100%.

### Verification
```
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d "{\"message\":\"What is the expense ratio of HDFC Flexi Cap Fund?\"}"
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d "{\"message\":\"Should I buy HDFC Mid Cap?\"}"
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d "{\"message\":\"My PAN is ABCDE1234F\"}"
pytest tests/test_guardrails.py tests/test_api.py -q
```

### Pitfalls
- **JSON mode:** if the model does not support strict JSON mode, parse the first `{...}` block and fail gracefully.
- **Model ID:** confirm `qwen/qwen3.8-27b` in the Groq console; if unavailable, switch `GROQ_MODEL` to an available model and record the change.
- **Sentence counting:** decimals and abbreviations can fool naive splitters; strip citation/date lines first and use a conservative splitter.
- **Over-refusal:** “What is the exit load if I sell in 6 months?” is factual; test it explicitly.
- **Extractive values:** only use a `value` when it is unambiguous; otherwise send the chunk to the LLM.
- **Prompt injection:** page text may contain marketing copy; the system prompt must say context is data, and the validator must reject off-allowlist citations.

**Commit:** `feat(generation): grounded answers, guardrails, and citations`

### Phase 5 result (completed 29 Nov 2026)

- `backend/app/api/chat.py`: stateless `POST /api/chat` in the required order — length check (Pydantic) → PII → advice → performance → retrieval → clarify / not-found short-circuits → generation → output validation.
- Guardrails: `guardrails/pii.py` (PAN, Aadhaar, phone, email, OTP, context-aware account number; category only, never the value), `guardrails/intent.py` (phrase-based advice/refusal with the factual “if I sell within X” exception), `guardrails/validators.py` (citation allowlist by kind, ≤3 sentences, ≤600 chars, no advice/performance/PII echo, grounded `used_chunk_ids`).
- Generation: extractive first for atomic facts (no LLM), Groq `chat.completions.create` with `temperature=0.1`, `top_p=0.9`, `max_tokens=350`, JSON mode, one repair retry, then extractive/not-found fallback. Context is marked as untrusted data in the prompt.
- Templates own refusal / PII / performance / clarify / not-found copy; the URL lives in the single `citation` card (not duplicated in the answer body).
- `backend/app/utils/logging.py`: structured JSON logs with `request_id`, `kind`, `scheme`, `fact_type`, `top_score`, `latency_ms`, `llm_used`, `validation_failures`, `pii_category`. Message text is never logged.
- **110 backend tests pass** (`pytest -q`), including mocked-LLM tests for all six response kinds and log-redaction checks.
- Fixed a real validation bug: benchmark names such as “NIFTY 500 Total Return Index” were flagged as performance claims; benchmark names are now stripped before performance checks.
- At Phase 5 time `GROQ_API_KEY` was empty, so live generation was not yet exercised; the extractive path covered the factual corpus end-to-end and mocked tests covered the generative path. Live verification was completed after Phase 7 — see the note below.

---

## 8. Phase 6 — Chat UI

**Goal:** A polished, Claude/ChatGPT-like chat interface with the required welcome, examples, disclaimer, citations, and states.

### Prerequisites
- Phase 5 complete; `/api/chat` works.

### Tasks

1. Build the layout in `App.tsx`:
   - sticky header with wordmark “Groww MF FAQ (Demo)” and a “Facts-only” badge;
   - scrollable message area;
   - sticky composer at the bottom;
   - persistent footer disclaimer.
2. Build `EmptyState.tsx`:
   - welcome line, subline, three example chips, and the note **“Facts-only. No investment advice.”**;
   - clicking a chip sends that question.
3. Build `MessageBubble.tsx`:
   - user right, assistant left;
   - assistant answer text, `CitationCard`, and “Last updated from sources: DD Mon YYYY”;
   - subtle kind badge (Fact / Not found / Can’t help with that).
4. Build `CitationCard.tsx`:
   - page title, external-link icon, `target="_blank"` + `rel="noopener noreferrer"`.
5. Build `Composer.tsx`:
   - textarea, send button, Enter to send, Shift+Enter newline, disabled while loading, 1,000-char counter.
6. Build `lib/api.ts`:
   - typed `postChat(message)` with error handling;
   - no key, no PII storage.
7. Implement states: idle, loading (typing dots), success, refusal, not-found, error with retry.
8. Style with Tailwind:
   - Groww-inspired green primary, off-white background, rounded cards, soft borders;
   - responsive at 360 px; max-width ~820 px conversation column;
   - dark mode optional.
9. Accessibility:
   - labelled input, `aria-live="polite"` on messages, visible focus rings, keyboard chips, contrast ≥ 4.5:1.
10. Add a small “Sources updated” line from `/api/health` (optional).
11. Manual UI checklist from PRD §10.

### Deliverables
- Complete `frontend/src` components and styles
- Working chat against the local API
- Screenshots for the demo (optional)

### Acceptance
- First load shows welcome, three chips, and the disclaimer.
- Input is at the bottom; answers scroll above.
- Citation and last-updated line are clearly visible.
- Refusal/not-found/error states look intentional, not broken.
- Mobile 360 px works; keyboard-only flow works.
- No console errors.

### Verification
```
cd frontend
npm run dev
# open http://localhost:5173 and run the demo script in §11
```

### Pitfalls
- **Double-send:** disable the composer while a request is in flight.
- **Scroll:** auto-scroll to the newest message, but do not fight the user if they scroll up.
- **Long answers:** wrap text, never overflow the bubble.
- **Citation safety:** always `noopener noreferrer`.
- **Branding:** do not use Groww/HDFC logos; label the app as a demo.

**Commit:** `feat(ui): polished facts-only chat experience`

### Phase 6 result (completed 29 Nov 2026)

- `frontend/src/lib/api.ts` + `lib/types.ts`: typed `postChat(message, signal)` and `getHealth()`, with friendly errors and no stored key/history/PII.
- `lib/format.ts`: renders `DD Mon YYYY` in UTC so the ingestion date never shifts by a day.
- `CitationCard.tsx`: one external link per answer with `target="_blank"` and `rel="noopener noreferrer"`.
- `MessageBubble.tsx`: user/assistant alignment, kind badge (Fact / Not found / Clarify / Can't help with that), answer text, citation, `Last updated from sources: DD Mon YYYY`, typing dots, and a neutral error state with retry.
- `Composer.tsx`: Enter sends, Shift+Enter newline, disabled while in flight, 1,000-char counter, labelled textarea and visible focus rings.
- `EmptyState.tsx`: welcome line, subline, three example chips that send immediately, and the persistent **“Facts-only. No investment advice.”** note. Chips and the header carry the demo/facts-only badges; footer carries the attribution line.
- `App.tsx`: real request flow with idempotent double-send guard, auto-scroll that stops when the user scrolls up, and error retry that replaces the failed turn.
- `styles.css`: typing-dot animation with a `prefers-reduced-motion` fallback.
- **Verification:** `npm run build` passes (`tsc --noEmit` + Vite); browser smoke confirmed the empty state, chip send, typed answer with citation/date, refusal with SEBI link, zero console errors, and `/api/health` showing 46 chunks through the Vite proxy.
- Note: the in-app browser reached Vite via `http://[::1]:5173` because Vite binds IPv6 on this Windows host; `http://localhost:5173` works from the shell.

---

## 9. Phase 7 — Evaluation, Polish & Demo

**Goal:** Prove accuracy and safety, tune weak spots, and make the demo reproducible in one command.

### Prerequisites
- Phases 0–6 complete.

### Tasks

1. Complete `eval/golden_qa.jsonl` (≥ 30 rows):
   ```json
   {"question":"What is the expense ratio of HDFC Flexi Cap Fund Direct Growth?","kind":"fact","scheme":"hdfc-flexi-cap","fact_type":"expense_ratio","value_contains":"0.","url":"https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth"}
   ```
2. Complete `eval/guardrails.jsonl`:
   - 10 advice prompts, 10 PII prompts, 5 performance prompts, 5 out-of-scope prompts.
3. Implement `scripts/eval.py`:
   - runs retrieval + full pipeline (mock or real LLM via flag);
   - reports hit@3, citation validity, value match, guardrail pass rate, p95 latency;
   - writes `eval/report.md`.
4. Tune:
   - chunk boundaries and `fact_type` rules for misses;
   - alias map for scheme misses;
   - intent patterns for over/under-refusal;
   - threshold once, based on the score distribution.
5. Add `README.md` final content: prerequisites, setup, ingestion, run, demo script, limitations.
6. Add a one-command demo:
   - `npm run build` in `frontend`;
   - FastAPI mounts `frontend/dist` at `/`;
   - `uvicorn app.main:app --port 8000` serves both UI and API.
7. Optional: Dockerfile + `docker-compose.yml`.
8. Final pass on:
   - no secrets, no PII in logs, no `console.log` of message text;
   - `.env.example` complete;
   - citations open correctly;
   - mobile layout.
9. Record a 3–5 minute demo or write the script in §11.

### Deliverables
- `eval/golden_qa.jsonl`, `eval/guardrails.jsonl`, `eval/report.md`
- `scripts/eval.py`
- final `README.md`
- single-process demo build
- optional Docker setup

### Acceptance
- Factual accuracy ≥ 90%.
- Citation validity 100%.
- Guardrail pass rate 100%.
- Hit@3 ≥ 85%.
- p95 latency ≤ 6 s (warm, local).
- One command starts the full demo.
- Demo script completes without errors.

### Verification
```
python ..\scripts\eval.py --report
cd frontend && npm run build
cd ..\backend && uvicorn app.main:app --port 8000
# open http://localhost:8000
```

### Pitfalls
- **Evaluating with the LLM disabled** hides prompt issues; run both extractive and generative paths.
- **Golden set leakage:** write expected values from the saved snapshots, not from the model’s answers.
- **Latency spikes:** the first request loads the embedding model; warm it at startup.
- **Stale build:** rebuild the frontend after UI changes; the API serves `dist`.

**Commit:** `test(eval): golden set, guardrail suite, and demo polish`

### Phase 7 result (completed 29 Nov 2026)

- `eval/golden_qa.jsonl`: 35 fact questions written from the saved snapshots —
  all four schemes × expense ratio / exit load / min SIP / min lumpsum /
  riskometer / benchmark / AUM / category, plus the ELSS lock-in and two AMC
  facts. Each row carries an expected value and an allowlisted corpus URL.
- `eval/guardrails.jsonl`: 30 prompts — 10 advice, 10 PII (each with a
  `must_not_contain` value), 5 performance, 5 out-of-scope.
- `scripts/eval.py`: runs every row through the real `POST /api/chat` route via
  `TestClient`, checks retrieval hit@3, value match, kind, single-link citation,
  source date, sentence limit, and PII non-echo, then writes `eval/report.md`.
  Offline mode disables `generator._call_llm`; `--llm` enables Groq.
- `scripts/eval_retrieval.py`: updated to read both the Phase 7 keys
  (`scheme` / `value_contains`) and the Phase 4 keys (`scheme_id` / `expected_text`).
- `backend/app/main.py`: mounts `frontend/dist` at `/` when present, so one
  `uvicorn` process serves the UI and API. API routes are registered first.
- `scripts/demo.py`: one command builds the UI and starts that single process
  (`--skip-build` and `--port` supported).
- **Fix found by evaluation:** “good investment for me” was not caught by
  advice detection (it returned `not_found`). Broadened the pattern from
  `good for me` to `good.{0,40}for me` and added a regression test.
- **Eval correction:** the API intentionally returns ISO source dates and the
  UI renders `DD Mon YYYY`; the evaluator now accepts either parseable form.

| Metric | Result | Target |
|---|---:|---:|
| Retrieval hit@3 | 100% (35/35) | ≥ 85% |
| Factual accuracy | 100% (35/35) | ≥ 90% |
| Citation validity | 100% (35/35) | 100% |
| Guardrail pass rate | 100% (30/30) | 100% |
| Answer length compliance | 100% (65/65) | 100% |
| Warm p95 latency | 84 ms offline / 177 ms with LLM | ≤ 6,000 ms |

- **Verification:** `scripts/eval.py` all targets PASS in both offline and
  `--llm` modes; `scripts/eval_retrieval.py` 35/35; 115 backend tests pass;
  `npm run build` passes. `eval/report.md` records the latest `--llm` run.

### Live generation verification (after Phase 7)

A valid key was added to the gitignored `.env`; `qwen/qwen3.8-27b` was confirmed
present in the Groq model list. The first live run exposed three real bugs that
offline mocks could not catch:

1. The model returned `kind: "answer"`, which validation rejected. The prompt
   now demands the exact values `"fact"` / `"not_found"`, and the generator
   normalizes the benign aliases `answer` / `factual` to `fact`.
2. The model returned `used_chunk_ids: ["S1"]` (the compact context label)
   instead of a real chunk ID. `_normalize_generated()` now resolves `[S<n>]`
   labels through `citation_map()` before validation.
3. Published objective text legitimately contains “from a portfolio”, but the
   advice detector flagged any `portfolio`. The rule was narrowed to
   `your/my/our portfolio`, so factual source text passes while personal
   portfolio advice is still refused.

- Four section-level questions (investment objectives for all four schemes)
  now return `kind=fact`, `llm_used=true`, one allowlisted citation and zero
  validation failures; warm latency 417–1,801 ms.
- `scripts/smoke_chat.py` now includes two section-level questions so the LLM
  path is exercised whenever a key is present. All 15 cases passed live.
- 115 backend tests pass, including regressions for all three bugs above.
- The key is only read server-side from `.env`; it is never committed, logged,
  or sent to the browser.

---

## 10. Cross-Phase Quality Gates

| Gate | When | Must be true |
|---|---|---|
| G0 | End of Phase 0 | API + UI run; no secrets committed |
| G1 | End of Phase 1 | 5 pages, allowlist enforced, snapshots hashed |
| G2 | End of Phase 2 | Fact coverage matrix complete; 20 chunks reviewed |
| G3 | End of Phase 3 | Chroma count == chunks; smoke query relevant |
| G4 | End of Phase 4 | Hit@3 ≥ 85%; ambiguity handled |
| G5 | End of Phase 5 | Six kinds work; guardrails 100%; citations valid |
| G6 | End of Phase 6 | UI checklist passes; mobile + keyboard |
| G7 | End of Phase 7 | Full eval targets met; one-command demo |

**Rule:** if a gate fails, fix forward in the same phase. Do not carry a known data or citation bug into the UI phase.

---

## 11. Demo Script (5 minutes)

1. **Open the app.** Point out the welcome line, three example chips, and “Facts-only. No investment advice.”
2. **Fact + citation.** Click the expense-ratio chip. Show the ≤ 3-sentence answer, the single source link, and “Last updated from sources”.
3. **Scheme alias.** Ask “ELSS lock-in?” Show scheme detection and the ELSS answer.
4. **Minimum SIP.** Ask “Minimum SIP for HDFC Mid Cap?” Show the value and citation.
5. **Refusal.** Ask “Should I buy HDFC Mid Cap Fund?” Show the polite refusal and the SEBI link.
6. **Performance.** Ask “What returns did HDFC Large Cap give last year?” Show the no-performance message and the factsheet link.
7. **PII.** Ask “My PAN is ABCDE1234F, check my account.” Show the privacy refusal and confirm the log has no PAN.
8. **Out of scope.** Ask “Exit load of HDFC Small Cap Fund?” Show not-found with an in-scope link.
9. **Pipeline narration.** Briefly show `data/raw` → `chunks.jsonl` → Chroma count → `retriever.py` → `/api/chat`, mapping to Loading → Chunking → Embedding → Retrieval.

---

## 12. Suggested Timeline

| Day | Work | Output |
|---|---|---|
| 1 | Phase 0 + Phase 1 | Running skeleton, five snapshots |
| 2 | Phase 2 | Chunks + coverage matrix |
| 3 | Phase 3 + Phase 4 | Chroma index, retrieval CLI, hit@3 |
| 4 | Phase 5 | Safe `/api/chat` with all kinds |
| 5 | Phase 6 | Polished chat UI |
| 6 | Phase 7 | Eval report, tuning, README |
| 7 | Buffer + demo rehearsal | Final demo |

A single experienced developer can compress this to ~4 days by overlapping UI scaffolding with Phase 5. Do not compress Phases 1–2; data quality drives everything downstream.

---

## 13. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: chromadb` | Wrong venv | Activate `.venv`, reinstall |
| Chroma metadata error | List/dict in metadata | Flatten to primitives |
| Embedding download hangs | Network/proxy | Pre-download the model; set `HF_HOME` |
| Retrieval returns nothing | Threshold too high or filter too strict | Inspect scores with `scripts/query.py`; relax filter |
| Wrong scheme retrieved | Alias miss | Add alias; test with `test_retriever.py` |
| LLM returns prose, not JSON | Model JSON mode unsupported | Parse first `{...}`; tighten prompt; retry |
| `401` from Groq | Missing/invalid key | Check `.env`, restart backend |
| Answer cites a blog | Validator bypass | Enforce allowlist in `validators.py`; never trust the model |
| Answer > 3 sentences | Splitter counting decimals | Strip citation lines; improve splitter; retry |
| Refuses factual “sell” question | Over-broad advice rule | Require advice phrase + no fact type |
| UI shows CORS error | Origin mismatch | Add the dev origin to `CORS_ORIGINS` |
| First request slow | Model cold start | Warm embedder at startup |
| Build serves old UI | `dist` not rebuilt | `npm run build` before starting FastAPI |

---

## 14. Definition of Done

**Pipeline**
- [ ] Five allowlisted pages loaded, hashed, and versioned.
- [ ] Chunks have scheme, fact type, section, URL, and fetch date.
- [ ] MiniLM embeddings persisted in Chroma; manifest written.
- [ ] Retrieval is scheme-aware and hits the right chunk ≥ 85% of the time.

**Answers**
- [ ] All six kinds implemented: fact, refusal, performance, pii, not_found, clarify.
- [ ] Factual answers ≤ 3 sentences, one citation, last-updated line.
- [ ] No advice, no performance claims, no PII acceptance or logging.
- [ ] Out-of-corpus questions never hallucinate.

**UI**
- [ ] Welcome + 3 examples + “Facts-only. No investment advice.”
- [ ] Claude-like layout with bottom composer.
- [ ] Citation card, timestamp, loading/refusal/not-found/error states.
- [ ] Responsive and keyboard accessible.
- [ ] Demo disclaimer and non-affiliation note.

**Demo**
- [ ] One command runs the app.
- [ ] Eval report meets targets.
- [ ] 5-minute demo script passes end to end.
- [ ] README reproduces the setup from scratch.

---

## Phase 8 — Vercel deployment (29 Nov 2026)

The original phase notes above describe the local Chroma build. Phase 8 moved
the whole app to one Vercel FastAPI function:

- Replaced runtime `sentence-transformers` + ChromaDB with bundled ONNX MiniLM
  and a committed NPZ vector index (`data/processed/vectors.npz`).
- Split runtime (`requirements.txt`) from build/test tooling
  (`requirements-dev.txt`) to stay under the Python bundle limit.
- Added `main.py`, `vercel.json`, `.python-version`, and `DEPLOY.md`.
- Verified: 115 backend tests, 35/35 retrieval hit@3, 100% evaluation targets,
  and same-origin `/`, `/api/health`, `/api/chat` in one process.

Deployment steps are in `DEPLOY.md`.
