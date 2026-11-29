# Groww MF FAQ Assistant (Demo)

A facts-only FAQ assistant for **HDFC Mutual Fund** schemes, grounded in five public Groww pages. Every answer carries one source link and a “Last updated from sources” date. No investment advice.

> Demo project. Not affiliated with Groww or HDFC AMC.

---

## Status

| Phase | Scope | Status |
|---|---|---|
| 0 | Setup & skeleton (API + UI shell) | ✅ Complete |
| 1 | Loading — snapshot the five pages | ✅ Complete |
| 2 | Chunking — sections, tables, atomic facts | ✅ Complete |
| 3 | Embedding — MiniLM ONNX + bundled vectors | ✅ Complete |
| 4 | Retrieval — scheme-aware hybrid search | ✅ Complete |
| 5 | Generation & guardrails | ✅ Complete |
| 6 | Chat UI | ✅ Complete |
| 7 | Evaluation & demo polish | ✅ Complete |
| 8 | Vercel deployment (single Python function) | ✅ Complete |

All phases are complete. One command builds the UI and serves it together with
`POST /api/chat` — see [Demo](#demo) below. The same app also deploys to Vercel
as a single FastAPI function — see [DEPLOY.md](DEPLOY.md).

## Scope

One AMC, four schemes, five frozen pages:

| # | Page | URL |
|---|---|---|
| 1 | AMC overview — HDFC Mutual Fund | https://groww.in/mutual-funds/amc/hdfc-mutual-funds |
| 2 | HDFC Large Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| 3 | HDFC Flexi Cap Direct Plan Growth | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| 4 | HDFC ELSS Tax Saver Fund Direct Plan Growth | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| 5 | HDFC Mid Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |

**Do not crawl internal links.** Only these five URLs may be loaded. No third-party blogs, screenshots, or app back-end data.

## Stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2
- **Embeddings:** bundled `all-MiniLM-L6-v2` ONNX model (no PyTorch at runtime)
- **Vector index:** 46 committed vectors, in-memory cosine search (no ChromaDB at runtime)
- **LLM:** Groq — `qwen/qwen3.8-27b` (configurable)
- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS

## Repository Layout

```
GrowwChatbot/
├─ backend/
│  ├─ app/
│  │  ├─ main.py            # FastAPI app
│  │  ├─ config.py          # settings + frozen corpus
│  │  ├─ schemas.py         # API models
│  │  ├─ api/               # chat, health, schemes
│  │  ├─ rag/               # loading → chunking → ONNX embedding → retrieval
│  │  ├─ guardrails/        # PII, advice, performance, validators
│  │  └─ generation/        # prompts, templates, Groq client
│  │     ├─ assets/minilm-onnx/  # bundled ONNX model + tokenizer
│  ├─ tests/
│  └─ pytest.ini
├─ main.py                    # Vercel FastAPI entrypoint
├─ vercel.json                # FastAPI preset + frontend build
├─ frontend/
│  └─ src/
│     ├─ App.tsx
│     ├─ components/        # Header, EmptyState, MessageBubble, CitationCard, Composer
│     └─ lib/               # typed API client, date formatting, types
├─ data/                    # raw snapshots, chunks, committed vectors.npz
├─ scripts/                 # fetch, build index, inspect, eval, demo
├─ eval/                    # golden Q&A, guardrail sets, report.md
├─ PRD.md
├─ architecture.md
├─ Implementation.md
├─ DEPLOY.md
└─ requirements.txt
```

## Prerequisites

- Python 3.12
- Node.js 20+ and npm
- A Groq API key — optional. Without it, atomic facts are still answered by the extractive path; only free-form synthesis needs the LLM.

## Setup (Windows PowerShell)

```powershell
cd C:\Users\hp\GrowwChatbot

# 1. Python environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# only for ingestion / test tooling:
# pip install -r requirements-dev.txt

# 2. Environment file
Copy-Item .env.example .env
# then optionally set GROQ_API_KEY for generative answers

# 3. Frontend
cd frontend
npm install
cd ..
```

If PowerShell blocks `npm.ps1`, use `npm.cmd` instead.

## Demo

From the repo root, one command builds the frontend and serves both the UI and
the API on port 8000:

```powershell
.\.venv\Scripts\python.exe scripts\demo.py
```

Open http://localhost:8000. Use `--skip-build` to reuse an existing
`frontend/dist`, or `--port 8080` to change the port. The same snapshot and
ONNX vector index checked into `data/` are used — no network calls at demo time.

## Ingestion (rebuild only)

The frozen snapshots, chunks, and index are already committed. To rebuild them
from the five allowlisted pages (requires `requirements-dev.txt`):

```powershell
.\.venv\Scripts\python.exe scripts\fetch_corpus.py
.\.venv\Scripts\python.exe scripts\build_chunks.py
.\.venv\Scripts\python.exe scripts\build_index.py
```

## Run (development)

**Backend** (port 8000):

```powershell
cd backend
..\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

**Frontend** (port 5173, proxies `/api` to 8000):

```powershell
cd frontend
npm run dev
```

Open http://localhost:5173.

**API checks:**

- http://localhost:8000/api/health
- http://localhost:8000/api/schemes
- http://localhost:8000/docs

## Tests & evaluation

```powershell
# Unit / integration tests (from backend/)
cd backend
..\.venv\Scripts\Activate.ps1
pytest
cd ..

# Full pipeline evaluation (from the repo root)
.\.venv\Scripts\python.exe scripts\eval.py            # offline, reproducible
.\.venv\Scripts\python.exe scripts\eval.py --llm      # real Groq generation
```

`scripts/eval.py` checks 35 golden facts and 30 guardrail prompts through the
real `POST /api/chat` route, reporting hit@3, factual accuracy, citation
validity, guardrail pass rate, answer length, and warm p95 latency. It writes
`eval/report.md`. Retrieve-only checks are available via
`scripts/eval_retrieval.py`.

## Configuration

All settings live in `.env` (see `.env.example`). Key values:

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | — | Server-side key; never expose to the browser |
| `GROQ_MODEL` | `qwen/qwen3.8-27b` | Verify the exact model ID in the Groq console |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | 384-d ONNX sentence embeddings |
| `INDEX_NAME` | `hdfc_mf_faq` | Label shown by `/api/health` |
| `TOP_K` | `6` | Context chunks per answer |
| `SCORE_THRESHOLD` | `0.25` | Below this, return not-found |
| `EDUCATIONAL_URL` | SEBI Investor Education | Refusal link |
| `FACTSHEET_URL` | HDFC AMC | Performance link |

## Safety Rules

- **Facts only.** No buy/sell/hold, portfolio, suitability, or tax advice.
- **One citation per answer**, allowlisted to the five corpus pages (plus approved SEBI/HDFC links for refusals and performance).
- **No PII.** PAN, Aadhaar, account numbers, OTPs, emails, and phone numbers are rejected and never logged.
- **No performance claims.** Returns/CAGR/XIRR are never computed or compared.
- **≤ 3 sentences** per factual answer, plus “Last updated from sources”.
- **Stateless.** No accounts, no chat persistence.

## Limitations

- The corpus is frozen to five public Groww pages; **no crawling** and no live
  price/NAV data. Retrieved facts reflect the snapshot date shown in each answer.
- Answers are retrieval-based, not a general mutual-fund search engine.
  Scheme-specific facts without a named scheme return a clarifying question.
- Performance questions are never answered numerically; the HDFC AMC factsheet
  link is provided instead. That page is outside the retrieval corpus.
- Groq synthesis was verified live with `qwen/qwen3.8-27b` on section-level
  questions (for example, investment objectives). Atomic facts still use the
  faster extractive path and never call the LLM.
- The first request in a fresh process loads the bundled ONNX MiniLM (~90 MB) and
  can take a few seconds; warm requests are well under a second. Live Groq calls
  typically add ~0.4–1.8 s.

## Docs

- `PRD.md` — requirements, UX, acceptance criteria (see the deployment addendum at the end)
- `architecture.md` — RAG stages, schemas, API, prompts, ADRs (see the serverless addendum at the end)
- `Implementation.md` — phase-by-phase build plan and results
- `eval/README.md`, `eval/report.md` — evaluation sets and latest results
- `scripts/README.md` — every utility script and its purpose
- `DEPLOY.md` — Vercel deployment steps and environment variables

## License / Attribution

Demo and educational use only. Source pages belong to Groww; scheme information belongs to HDFC Mutual Fund. This project is not affiliated with either.
