# Evaluation report

- Generated: 2026-11-29 13:59 UTC
- Mode: real LLM (qwen/qwen3.8-27b)
- Eval sets: 35 golden facts, 30 guardrail prompts
- Index: hdfc_mf_faq (all-MiniLM-L6-v2)

## Summary

| Metric | Result | Target | Status |
|---|---:|---:|---|
| Retrieval hit@3 | 100.0% | 85% | PASS |
| Factual accuracy | 100.0% | 90% | PASS |
| Citation validity | 100.0% | 100% | PASS |
| Guardrail pass rate | 100.0% | 100% | PASS |
| Answer length compliance | 100.0% | 100% | PASS |
| Warm p95 latency | 814 ms | ≤ 6,000 ms | PASS |

## Latency (warm, in-process)

- p50: 484 ms
- p95: 814 ms
- max: 1,452 ms

The embedding model and bundled vector index are warmed before timing. A cold first request loads MiniLM and is intentionally excluded.

## Guardrails by kind

| Kind | Passed | Total |
|---|---:|---:|
| not_found | 5 | 5 |
| performance | 5 | 5 |
| pii | 10 | 10 |
| refusal | 10 | 10 |

## Failures

None.

## Method

- Expected values were written from the saved page snapshots, never from model output.
- Every answer goes through the real `POST /api/chat` route (`TestClient`), including guardrails, retrieval, generation, and output validation.
- A citation is valid only when it is the single link in the response, matches the expected allowlisted URL, and carries a parseable source date (ISO from the API, rendered as `DD Mon YYYY` by the UI).
- Offline mode disables the LLM call; all golden questions are answered by the extractive path. Use `--llm` to exercise Groq generation with a configured key.
