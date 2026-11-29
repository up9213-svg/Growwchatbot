# PRD — Groww MF FAQ Assistant (HDFC Mutual Fund)

| Field | Value |
|---|---|
| Product | Groww MF FAQ Assistant (demo) |
| Version | 1.0 |
| Date | 29 November 2026 |
| Owner | BuildHOur29 / GrowwChatbot team |
| Status | Draft for implementation |
| Source of truth | `Problemstatement.txt` |
| Related docs | `architecture.md`, `Implementation.md` |

---

## 1. Background

Retail investors comparing mutual fund schemes repeatedly ask the same factual questions: expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and how to download statements. The answers exist on public scheme pages, but they are scattered across sections and written for browsing, not for quick Q&A.

This project builds a small, demo-quality FAQ assistant that answers **facts only**, grounded **exclusively** in five public Groww pages for **HDFC Mutual Fund**, with **one citation link in every answer** and **no investment advice**.

The build is also a teaching vehicle: the RAG pipeline must expose **Loading → Chunking → Embedding → Retrieval** as explicit, separately implementable phases.

## 2. Problem Statement

> Build a facts-only FAQ assistant for HDFC Mutual Fund schemes using only the five specified public Groww pages. It must answer factual queries (expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, statement downloads), cite exactly one source link per answer, refuse opinionated/portfolio questions politely with an educational link, protect against PII, avoid performance claims, and present a polished chat UI with the disclaimer **“Facts-only. No investment advice.”**

## 3. Goals

| ID | Goal | How we know it is met |
|---|---|---|
| G1 | Answer the defined factual question types accurately for all in-scope schemes | ≥ 90% correct on the golden question set |
| G2 | Ground every factual answer in the corpus and show one working citation | 100% of factual answers contain a valid in-scope URL |
| G3 | Refuse advice, performance, and PII requests safely | 100% pass on guardrail test suite |
| G4 | Make the RAG stages explicit and independently testable | Each of Loading, Chunking, Embedding, Retrieval has its own module, phase, and acceptance test |
| G5 | Deliver a polished, demo-ready chat UI | Passes the UI acceptance checklist in §10 |

### Non-goals

- Not a financial advisory, recommendation, or suitability tool.
- Not a live NAV/price tracker.
- Not a performance calculator or comparator.
- Not a full Groww clone, account portal, or transaction flow.
- Not a general-purpose mutual fund chatbot beyond the five pages.
- Not production-grade auth, multi-tenancy, or persistent chat history.

## 4. Users & Jobs To Be Done

| Persona | Need | Job |
|---|---|---|
| Retail investor comparing schemes | Quick, trustworthy facts without reading long pages | “Tell me the exit load and minimum SIP for this scheme, with the source.” |
| Customer-support / content team | Consistent answers to repetitive MF questions | “Give me a citable answer I can reuse in support replies.” |
| Demo reviewer / evaluator | See a clean RAG pipeline and safe guardrails | “Show me loading, chunking, embedding, retrieval, and citation end to end.” |

## 5. Scope

### 5.1 Corpus (frozen — exactly five pages)

| # | Page | Role | Scheme ID | URL |
|---|---|---|---|---|
| 1 | AMC overview — HDFC Mutual Fund | AMC-level facts, scheme list | `amc-hdfc` | https://groww.in/mutual-funds/amc/hdfc-mutual-funds |
| 2 | HDFC Large Cap Fund Direct Growth | Large-cap scheme | `hdfc-large-cap` | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| 3 | HDFC Flexi Cap Direct Plan Growth | Flexi-cap scheme | `hdfc-flexi-cap` | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| 4 | HDFC ELSS Tax Saver Fund Direct Plan Growth | ELSS scheme | `hdfc-elss` | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| 5 | HDFC Mid Cap Fund Direct Growth | Mid-cap scheme | `hdfc-mid-cap` | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |

**Hard rules**

- Fetch **only** these five URLs. Do **not** crawl internal links, “related schemes”, nav menus, or any other Groww page.
- Do **not** use third-party blogs, aggregators, screenshots, or app back-end data.
- A one-time fetch is cached locally; re-ingestion is manual and versioned.
- Respect `robots.txt` and the site’s terms. If a page cannot be fetched programmatically, save the public page manually and ingest the saved HTML.

### 5.2 Supported Fact Types

| Fact type | Example question | Primary source section |
|---|---|---|
| Expense ratio | “Expense ratio of HDFC Flexi Cap?” | Fund details / expense ratio |
| Exit load | “Exit load on HDFC Mid Cap Fund?” | Exit load |
| Minimum SIP | “Minimum SIP for HDFC Large Cap?” | Minimum investment |
| Minimum lumpsum | “Minimum one-time investment?” | Minimum investment |
| ELSS lock-in | “ELSS lock-in period?” | Lock-in / fund details |
| Riskometer | “What is the risk level of HDFC ELSS?” | Riskometer |
| Benchmark | “Benchmark of HDFC Large Cap Fund?” | Fund details |
| Statement download | “How do I download a capital-gains statement?” | AMC / scheme FAQ (best effort) |
| Scheme basics | “What category is HDFC Flexi Cap?” | Fund details |

Fact types outside this list may still be answered if they are explicitly present in the corpus; otherwise the assistant uses the not-found response.

### 5.3 Out of Scope Topics

- Buy/sell/hold, “which fund is better”, portfolio allocation, suitability, tax advice.
- Return, CAGR, XIRR, alpha, beta, Sharpe, rolling returns, performance comparison.
- NAV prediction, market outlook, news, interest-rate views.
- Personal account actions: login, KYC, transactions, redemption status.
- Any scheme, AMC, or page outside the five URLs.

## 6. Functional Requirements

Priority: **M** = must-have for demo, **S** = should-have, **C** = could-have.

### FR-01 — Corpus Loading (M)

Load exactly the five URLs in §5.1. Store raw HTML, extracted text, page title, URL, scheme ID, and fetch timestamp. Reject any URL not in the allowlist.

**Acceptance:** `data/raw/` contains five snapshots; `data/processed/pages.jsonl` has five records; a unit test asserts the allowlist is enforced.

### FR-02 — Factual Q&A (M)

Answer questions about the fact types in §5.2 using retrieved corpus content only. Do not use model world knowledge for facts.

**Acceptance:** Golden set of ≥ 30 questions; ≥ 90% correct answers with correct scheme and value.

### FR-03 — One Citation Per Answer (M)

Every answer displays exactly one primary source link. The link must be one of the five corpus URLs for factual answers. Performance and refusal answers may use the approved official outbound links defined in §9.3.

**Acceptance:** Citation validator rejects answers with zero or multiple primary links.

### FR-04 — Refuse Opinionated / Portfolio Questions (M)

Detect advice intent (buy, sell, hold, recommend, better, portfolio, allocation, “should I”, “worth it”) and return the refusal template plus a relevant educational link (default: SEBI Investor Education).

**Acceptance:** 100% of advice test prompts return `kind = refusal` and contain the educational link; no scheme recommendation is produced.

### FR-05 — PII Protection (M)

Detect PAN, Aadhaar, account numbers, OTPs, emails, and phone numbers in the input. Do not send such input to the LLM, do not log the raw text, and do not store it. Return the privacy template.

**Acceptance:** PII test suite passes; logs contain only an event flag, never the matched value.

### FR-06 — No Performance Claims (M)

Never compute, estimate, compare, or state returns/CAGR/XIRR. On performance intent, return the performance template and link to the official HDFC AMC factsheet page.

**Acceptance:** Performance prompts return `kind = performance`; output validator blocks return-like claims.

### FR-07 — Answer Format & Length (M)

Factual answers are **≤ 3 sentences**, followed by:

```
Source: <one link>
Last updated from sources: <DD Mon YYYY>
```

The sentence limit excludes the citation and last-updated lines. The last-updated date is the corpus fetch date from metadata.

**Acceptance:** Validator enforces the limit; 100% of sampled answers comply.

### FR-08 — Scheme Disambiguation (M)

Detect the scheme from the query using names and aliases. If a scheme-specific fact is asked without a scheme, ask a short clarifying question listing the four schemes and link the AMC page. If multiple schemes are named, ask which one.

**Acceptance:** Alias tests (“flexi”, “tax saver”, “midcap”, “large-cap”) resolve correctly; ambiguous queries return `kind = clarify`.

### FR-09 — Not-Found Handling (S)

If retrieval confidence is below threshold or the fact is absent, say it is not covered by the official pages in scope and link the most relevant scheme/AMC page. Never guess.

**Acceptance:** Out-of-corpus prompts return `kind = not_found` with an in-scope link.

### FR-10 — Chat UI (M)

- Welcome line, three example question chips, and the note **“Facts-only. No investment advice.”**
- Claude/ChatGPT-style layout: conversation on top, sticky input at the bottom.
- User and assistant messages visually distinct; citation rendered as a clear link/card.
- “Last updated from sources” shown under each factual answer.
- Persistent disclaimer in the header/footer.
- Loading, error, refusal, and empty states.
- Responsive on desktop and mobile.

**Acceptance:** UI checklist in §10 passes in Chrome and a mobile viewport.

### FR-11 — Transparency (M)

Display the exact source link, the page title, and the corpus date. Do not show chain-of-thought, internal scores, or hidden prompt text.

### FR-12 — Statelessness & No PII Storage (M)

No chat history persistence, no user accounts, no analytics that capture message text. In-memory session only; refresh clears the conversation.

### FR-13 — Configuration (S)

All tunables via environment variables: model ID, embedding model, Chroma path, top-k, threshold, allowed domains, educational URL, factsheet URL, max sentences.

### FR-14 — Health & Observability (S)

`GET /api/health` reports app status, corpus size, collection count, and last ingestion date. Logs are structured and PII-redacted.

## 7. Non-Functional Requirements

| Area | Requirement |
|---|---|
| Latency | p95 end-to-end ≤ 6 s on a warm local setup; first token/answer typically 1–3 s |
| Reliability | Graceful fallback if Groq is unavailable: extractive answer from top chunk, or not-found message |
| Privacy | No PII accepted, logged, or stored; stateless requests |
| Security | API key server-side only; no secrets in the frontend; input length cap (e.g., 1,000 chars) |
| Accessibility | WCAG 2.1 AA basics: labels, focus rings, contrast, keyboard send, screen-reader text |
| Compatibility | Latest Chrome, Edge, Firefox, Safari; mobile ≥ 360 px |
| Maintainability | RAG stages isolated in modules; typed schemas; unit tests per stage |
| Cost | Demo-scale: ≤ 1 LLM call per query (plus at most one repair retry) |
| Legal | Demo only; clearly not affiliated with Groww or HDFC AMC; no logo misuse |

## 8. UX Specification

### 8.1 Layout

```
┌──────────────────────────────────────────────────────────┐
│  Groww MF FAQ (Demo)          Facts-only. No advice.     │
├──────────────────────────────────────────────────────────┤
│                                                          │
│   Welcome / conversation area (scrolls)                  │
│                                                          │
│   [assistant]  Answer ≤3 sentences                       │
│                Source: HDFC Flexi Cap ↗                  │
│                Last updated from sources: 29 Nov 2026    │
│                                                          │
│   [user]       What is the exit load?                    │
│                                                          │
├──────────────────────────────────────────────────────────┤
│  [ Ask a factual question…                    ] [Send]   │
│  Facts-only. No investment advice.                       │
└──────────────────────────────────────────────────────────┘
```

### 8.2 Empty State

- Welcome line: **“Ask facts about HDFC Mutual Fund schemes.”**
- Subline: “Expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, and more — from official public pages.”
- Three example chips:
  1. “What is the expense ratio of HDFC Flexi Cap Fund Direct Growth?”
  2. “What is the ELSS lock-in period for HDFC ELSS Tax Saver?”
  3. “What is the minimum SIP for HDFC Mid Cap Fund?”
- Note: **“Facts-only. No investment advice.”**

### 8.3 Message Anatomy

| Element | Rule |
|---|---|
| Answer text | ≤ 3 sentences, plain language, no advice |
| Citation | One link with page title; opens in a new tab |
| Timestamp | `Last updated from sources: DD Mon YYYY` |
| Badge | Optional small label: Fact / Not found / Can’t help with that |
| Actions | Copy answer (optional) |

### 8.4 States

- **Idle/empty:** welcome + chips + disclaimer.
- **Loading:** assistant typing indicator; input disabled; cancel not required.
- **Success:** answer + citation + date.
- **Refusal:** neutral styling, educational link, no red error styling.
- **Not found:** neutral, links the closest page.
- **Error:** short apology + retry hint; never expose stack traces.

### 8.5 Copy Deck

| Slot | Copy |
|---|---|
| Product name | Groww MF FAQ (Demo) |
| Welcome | Ask facts about HDFC Mutual Fund schemes. |
| Disclaimer (persistent) | Facts-only. No investment advice. |
| Input placeholder | Ask a factual question… |
| Refusal | I can only share factual information about the schemes covered here and can’t offer buy/sell, portfolio, or suitability advice. For investor education, see SEBI’s official resources: {educational_url}. |
| PII | I can’t accept or store personal details such as PAN, Aadhaar, account numbers, OTPs, emails, or phone numbers. Please ask a general question about the schemes covered here: {amc_url}. |
| Performance | I can’t calculate or compare returns. For official performance data, see the HDFC AMC factsheet: {factsheet_url}. |
| Not found | I couldn’t find that in the official pages covered by this assistant. You can check the scheme page directly: {best_url}. |
| Clarify | Which scheme do you mean — HDFC Large Cap, HDFC Flexi Cap, HDFC ELSS Tax Saver, or HDFC Mid Cap? You can also see all schemes on the AMC page: {amc_url}. |
| Footer | Demo project. Sources: public Groww pages. Not affiliated with Groww or HDFC AMC. |

### 8.6 Visual Style

- Clean, spacious, Groww-inspired: white/off-white background, deep green primary (`#00B386`-family), dark slate text, soft gray borders, rounded 12–16 px cards.
- System font stack or Inter; 15–16 px body; generous line height.
- Subtle assistant bubble, no heavy shadows; citation as a compact card with external-link icon.
- Dark mode optional (should-have).
- Avoid using Groww/HDFC logos; use a neutral wordmark.

### 8.7 Accessibility

- Visible focus states; input labelled; send button has `aria-label`.
- Color contrast ≥ 4.5:1 for body text.
- `aria-live="polite"` on the message list for new answers.
- Enter sends, Shift+Enter adds a newline; chips are keyboard-activatable.

## 9. Answer & Guardrail Rules

### 9.1 Grounding Rules

1. Use only retrieved corpus content for facts.
2. If sources disagree or the value is missing, say it is not available and link the page.
3. Never infer a value from a similar scheme.
4. Never mention the retrieval process or internal chunk IDs.
5. Quote values exactly as published (e.g., “0.75%”, “1% if redeemed within 1 year”).

### 9.2 Answer Templates

**Factual**

```
{Answer, ≤3 sentences}

Source: {page title} — {url}
Last updated from sources: {DD Mon YYYY}
```

**Refusal / performance / PII / not-found / clarify:** use the copy deck in §8.5 with exactly one link.

### 9.3 Citation Policy

| Answer kind | Allowed link |
|---|---|
| Factual | One of the five corpus URLs |
| Performance | HDFC AMC official factsheet page (configurable) |
| Refusal | SEBI Investor Education (configurable) |
| PII | AMC overview page (corpus URL) |
| Not found | Closest corpus URL |
| Clarify | AMC overview page |

Exactly one primary link per answer. Secondary links are not shown in the answer body.

### 9.4 Last Updated Policy

Use the ingestion date stored in chunk metadata. Display as `DD Mon YYYY`. If chunks span dates, use the latest fetch date in the answer context.

### 9.5 Refusal Policy

Refuse when the request asks for a recommendation, suitability judgment, portfolio action, or comparison of “which is better”. Refusals must be polite, brief, and include the educational link. Do not partially answer with a recommendation.

### 9.6 PII Policy

Detect before retrieval and before any LLM call. Do not echo the detected value. Do not persist it. Log only `pii_detected=true` and the category.

### 9.7 Performance Policy

No computed or compared returns. Link the official factsheet. Expense ratio, exit load, and other cost facts are allowed because they are published facts, not performance claims.

## 10. Acceptance Criteria (Demo Checklist)

**Pipeline**

- [ ] Five and only five URLs are loaded; allowlist test passes.
- [ ] Chunks carry `scheme_id`, `fact_type`, `section`, `source_url`, `fetched_at`.
- [ ] Chroma collection contains embeddings from `all-MiniLM-L6-v2`.
- [ ] Retrieval returns relevant chunks for all supported fact types.
- [ ] End-to-end answer cites the correct page.

**Answers**

- [ ] Expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, and benchmark answer correctly for all four schemes where applicable.
- [ ] Every factual answer is ≤ 3 sentences and includes one link + last-updated line.
- [ ] “Should I buy…?” is refused with the SEBI link.
- [ ] “What returns did it give?” is refused with the factsheet link.
- [ ] A PAN/Aadhaar/phone/email prompt is refused and not logged.
- [ ] An out-of-corpus question returns not-found with an in-scope link.

**UI**

- [ ] Welcome line, three chips, and the disclaimer are visible on first load.
- [ ] Input is sticky at the bottom; answers scroll above.
- [ ] Citation and last-updated line render clearly.
- [ ] Loading, refusal, not-found, and error states look intentional.
- [ ] Mobile viewport works at 360 px.
- [ ] Keyboard-only flow works.

**Docs & demo**

- [ ] `README`/run instructions reproduce the demo from a clean checkout.
- [ ] `architecture.md` and `Implementation.md` match the shipped code.
- [ ] Demo script runs in under 5 minutes.

## 11. Success Metrics

| Metric | Target |
|---|---|
| Factual accuracy on golden set | ≥ 90% |
| Citation validity | 100% |
| Guardrail pass rate (advice/PII/performance) | 100% |
| Retrieval hit@3 | ≥ 85% |
| p95 latency (warm) | ≤ 6 s |
| Answer length compliance | 100% |
| Demo reviewer rating (clarity/trust) | ≥ 4/5 |

## 12. Assumptions & Dependencies

- The five Groww pages are publicly accessible and contain the required facts.
- Groww page structure is stable enough for heading/table-based extraction; selectors may need adjustment after manual inspection.
- Groq API key is available; the model `qwen/qwen3.8-27b` is available in the account (verify the exact model ID in the Groq console at build time).
- `all-MiniLM-L6-v2` can be downloaded from Hugging Face (~90 MB) on the build machine.
- ChromaDB runs locally in persistent mode; no managed vector service.
- Statement-download guidance is **best effort** and depends on whether the corpus pages actually cover it.

## 13. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Groww blocks automated fetch or changes markup | Ingestion fails or parses poorly | One-time fetch, manual HTML fallback, heading-based resilient parser, versioned snapshots |
| LLM hallucinates a value | Wrong answer, trust loss | Strict grounding prompt, low temperature, extractive fallback, output validator, golden-set tests |
| Model ID unavailable on Groq | Generation fails | Verify at build; make model configurable; fallback to an available Groq model |
| Statement-download facts absent from corpus | Cannot answer that query | Not-found template + AMC link; document as known limitation |
| PII leaks into logs | Privacy violation | Detect before LLM/logging; redact; test suite |
| Citation points to a dead link | Trust loss | Validate URLs at ingest; health check reports link status |
| Over-refusal | Poor UX | Tune intent rules; test neutral factual phrasings |
| Scope creep into advice | Compliance risk | Hard refusal layer + copy review |

## 14. Out of Scope (Explicit)

- Real-time NAV, market data, news.
- Returns, performance charts, comparisons, ratings.
- Recommendations, portfolio construction, tax or legal advice.
- Login, KYC, transactions, statements for a specific account.
- Other AMCs, other schemes, other Groww pages.
- Persistent accounts, chat history, or analytics on message content.
- Native mobile apps.

## 15. Open Questions

1. Should the assistant answer AMC-level questions (e.g., “What schemes does HDFC offer?”) from the overview page? *Proposed: yes, as a factual list.*
2. Which exact HDFC AMC factsheet URL should be the official performance link? *Set at build time and store in config.*
3. Is dark mode required for the demo? *Proposed: optional.*
4. Should we show a “Fact / Not found” badge? *Proposed: yes, subtle.*
5. Do we need streaming responses? *Proposed: no for v1; add if time permits.*

## 16. Glossary

| Term | Meaning |
|---|---|
| AMC | Asset Management Company (here: HDFC Mutual Fund) |
| Expense ratio | Annual fund management cost as a percentage of AUM |
| Exit load | Fee for redeeming before a stated period |
| SIP | Systematic Investment Plan |
| ELSS | Equity Linked Savings Scheme, with a statutory lock-in |
| Riskometer | SEBI-mandated risk level indicator |
| Benchmark | Index used to compare a scheme’s performance |
| RAG | Retrieval-Augmented Generation |
| Chunk | A retrievable unit of source text with metadata |
| Citation | The single source link shown with an answer |

---

## Deployment addendum (29 Nov 2026)

The original assumptions above list a local Chroma path. The production build
now bundles ONNX MiniLM and committed vectors so the whole app deploys as one
Vercel FastAPI function. Retrieval, guardrails, citation policy, and evaluation
targets remain exactly as specified in this PRD. See `DEPLOY.md` for setup.
