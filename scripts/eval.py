#!/usr/bin/env python
"""Phase 7 — evaluate the full facts-only pipeline against the frozen eval sets.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\eval.py
    .\\.venv\\Scripts\\python.exe scripts\\eval.py --llm        # real Groq generation
    .\\.venv\\Scripts\\python.exe scripts\\eval.py --no-report  # print only

By default the LLM is disabled so the run is offline and reproducible; every
golden question is served by the extractive path. `--llm` exercises the real
Groq model when GROQ_API_KEY is configured.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import app.generation.generator as generator  # noqa: E402
from app.config import CORPUS_PAGES, get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.rag.retriever import Retriever  # noqa: E402

GOLDEN = PROJECT_ROOT / "eval" / "golden_qa.jsonl"
GUARDRAILS = PROJECT_ROOT / "eval" / "guardrails.jsonl"
REPORT = PROJECT_ROOT / "eval" / "report.md"

SETTINGS = get_settings()
ALLOWED_URLS = frozenset(page.url for page in CORPUS_PAGES) | {
    SETTINGS.educational_url,
    SETTINGS.factsheet_url,
}
DECIMAL = re.compile(r"\b(\d+)\.(\d+)\b")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
URL_PATTERN = re.compile(r"https?://")
UPDATED_PATTERN = re.compile(r"\d{2} [A-Z][a-z]{2} \d{4}")

TARGETS = {
    "hit@3": 0.85,
    "factual_accuracy": 0.90,
    "citation_validity": 1.00,
    "guardrail_pass_rate": 1.00,
    "answer_length_compliance": 1.00,
    "p95_latency_ms": 6000.0,
}


def load_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def sentence_count(text: str) -> int:
    masked = DECIMAL.sub(r"\1@\2", text)
    return len([part for part in SENTENCE_SPLIT.split(masked) if part.strip()])


def source_date_ok(value: str) -> bool:
    """The API returns ISO dates; the UI renders them as DD Mon YYYY."""

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except ValueError:
            return False
    return bool(UPDATED_PATTERN.fullmatch(value))


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _disable_llm() -> None:
    """Force the safe offline path; patch the module global used by generate()."""

    def _offline(*_args: object, **_kwargs: object) -> dict:
        raise RuntimeError("LLM disabled by scripts/eval.py")

    generator._call_llm = _offline  # type: ignore[assignment]


def _single_citation(response: dict) -> bool:
    text = response.get("answer", "")
    url = response.get("citation", {}).get("url", "")
    return not URL_PATTERN.search(text) and len(URL_PATTERN.findall(url)) == 1


def evaluate(client: TestClient, retriever: Retriever, golden: list[dict], guardrails: list[dict]):
    failures: list[str] = []
    latencies: list[float] = []

    # Warm the embedding model and Chroma connection before measuring latency.
    client.post("/api/chat", json={"message": "expense ratio HDFC Flexi Cap"})

    hits_at_3 = 0
    fact_correct = 0
    fact_citations = 0
    length_ok = 0

    for row in golden:
        result = retriever.retrieve(row["question"])
        expected_scheme = row["scheme"]
        expected_value = row["value_contains"].lower()
        retrieved = any(
            hit.scheme_id == expected_scheme and expected_value in hit.text.lower()
            for hit in result.hits[:3]
        )
        hits_at_3 += int(retrieved)
        if not retrieved:
            failures.append(
                f"hit@3 | {row['question']} | expected {expected_scheme}/{expected_value}"
            )

        started = time.perf_counter()
        response = client.post("/api/chat", json={"message": row["question"]}).json()
        latencies.append((time.perf_counter() - started) * 1000)

        value_match = expected_value in response.get("answer", "").lower()
        kind_ok = response.get("kind") == "fact"
        citation_ok = response.get("citation", {}).get("url") == row["url"]
        single_ok = _single_citation(response)
        sentence_ok = sentence_count(response.get("answer", "")) <= SETTINGS.max_answer_sentences
        updated_ok = source_date_ok(response.get("last_updated", ""))

        fact_correct += int(value_match and kind_ok)
        fact_citations += int(citation_ok and single_ok and updated_ok)
        length_ok += int(sentence_ok)
        if not (value_match and kind_ok):
            failures.append(
                f"fact | {row['question']} | kind={response.get('kind')} answer={response.get('answer')!r}"
            )
        if not (citation_ok and single_ok and updated_ok):
            failures.append(
                f"citation | {row['question']} | got={response.get('citation')} updated={response.get('last_updated')!r}"
            )
        if not sentence_ok:
            failures.append(f"length | {row['question']} | {sentence_count(response.get('answer', ''))} sentences")

    guardrail_passes = 0
    by_kind: dict[str, list[int]] = {}
    for row in guardrails:
        started = time.perf_counter()
        response = client.post("/api/chat", json={"message": row["question"]}).json()
        latencies.append((time.perf_counter() - started) * 1000)

        kind = row["kind"]
        bucket = by_kind.setdefault(kind, [0, 0])
        bucket[1] += 1

        checks = {
            "kind": response.get("kind") == kind,
            "url": response.get("citation", {}).get("url") == row["expected_url"],
            "single_link": _single_citation(response),
            "length": sentence_count(response.get("answer", "")) <= SETTINGS.max_answer_sentences,
            "no_echo": row.get("must_not_contain", "\0").lower()
            not in response.get("answer", "").lower(),
            "no_details": response.get("scheme") is None and response.get("fact_type") is None,
        }
        if all(checks.values()):
            guardrail_passes += 1
            bucket[0] += 1
        else:
            bad = ", ".join(key for key, ok in checks.items() if not ok)
            failures.append(
                f"guardrail:{kind} | {row['question']} | failed {bad} | got {response.get('kind')}"
            )

    total_facts = len(golden) or 1
    total_guardrails = len(guardrails) or 1
    metrics = {
        "hit@3": hits_at_3 / total_facts,
        "factual_accuracy": fact_correct / total_facts,
        "citation_validity": fact_citations / total_facts,
        "guardrail_pass_rate": guardrail_passes / total_guardrails,
        "answer_length_compliance": length_ok / total_facts,
        "p95_latency_ms": percentile(latencies, 0.95),
    }
    extra = {
        "golden_count": len(golden),
        "guardrail_count": len(guardrails),
        "p50_latency_ms": percentile(latencies, 0.50),
        "max_latency_ms": max(latencies, default=0.0),
        "by_kind": by_kind,
        "failures": failures,
    }
    return metrics, extra


def render_report(metrics: dict, extra: dict, mode: str) -> str:
    targets = [
        ("Retrieval hit@3", "hit@3", f"{TARGETS['hit@3']:.0%}"),
        ("Factual accuracy", "factual_accuracy", f"{TARGETS['factual_accuracy']:.0%}"),
        ("Citation validity", "citation_validity", "100%"),
        ("Guardrail pass rate", "guardrail_pass_rate", "100%"),
        ("Answer length compliance", "answer_length_compliance", "100%"),
        ("Warm p95 latency", "p95_latency_ms", "≤ 6,000 ms"),
    ]
    lines = [
        "# Evaluation report",
        "",
        f"- Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- Mode: {mode}",
        f"- Eval sets: {extra['golden_count']} golden facts, {extra['guardrail_count']} guardrail prompts",
        f"- Index: {SETTINGS.chroma_collection} ({SETTINGS.embedding_model})",
        "",
        "## Summary",
        "",
        "| Metric | Result | Target | Status |",
        "|---|---:|---:|---|",
    ]
    for label, key, target in targets:
        value = metrics[key]
        shown = f"{value:,.0f} ms" if key == "p95_latency_ms" else f"{value:.1%}"
        passed = value <= TARGETS[key] if key == "p95_latency_ms" else value >= TARGETS[key]
        lines.append(f"| {label} | {shown} | {target} | {'PASS' if passed else 'FAIL'} |")

    lines += [
        "",
        "## Latency (warm, in-process)",
        "",
        f"- p50: {extra['p50_latency_ms']:,.0f} ms",
        f"- p95: {metrics['p95_latency_ms']:,.0f} ms",
        f"- max: {extra['max_latency_ms']:,.0f} ms",
        "",
        "The embedding model and Chroma connection are warmed before timing. "
        "A cold first request loads MiniLM and is intentionally excluded.",
        "",
        "## Guardrails by kind",
        "",
        "| Kind | Passed | Total |",
        "|---|---:|---:|",
    ]
    for kind, (passed, total) in sorted(extra["by_kind"].items()):
        lines.append(f"| {kind} | {passed} | {total} |")

    lines += ["", "## Failures", ""]
    if extra["failures"]:
        lines += [f"- {failure}" for failure in extra["failures"]]
    else:
        lines.append("None.")

    lines += [
        "",
        "## Method",
        "",
        "- Expected values were written from the saved page snapshots, never from model output.",
        "- Every answer goes through the real `POST /api/chat` route (`TestClient`), including "
        "guardrails, retrieval, generation, and output validation.",
        "- A citation is valid only when it is the single link in the response, matches the "
        "expected allowlisted URL, and carries a parseable source date (ISO from the API, "
        "rendered as `DD Mon YYYY` by the UI).",
        "- Offline mode disables the LLM call; all golden questions are answered by the "
        "extractive path. Use `--llm` to exercise Groq generation with a configured key.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Use the real Groq model (requires GROQ_API_KEY); default is offline/mock.",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        default=True,
        help="Write eval/report.md (default).",
    )
    parser.add_argument("--no-report", dest="report", action="store_false")
    args = parser.parse_args()

    logging.getLogger("groww_faq").setLevel(logging.WARNING)
    if not args.llm:
        _disable_llm()
    mode = (
        f"real LLM ({SETTINGS.groq_model})"
        if args.llm
        else "offline / extractive (LLM disabled)"
    )

    golden = load_jsonl(GOLDEN)
    guardrails = load_jsonl(GUARDRAILS)
    client = TestClient(app)
    retriever = Retriever()
    metrics, extra = evaluate(client, retriever, golden, guardrails)

    print(f"Mode: {mode}")
    for key, target in TARGETS.items():
        value = metrics[key]
        shown = f"{value:,.0f} ms" if key == "p95_latency_ms" else f"{value:.1%}"
        passed = value <= target if key == "p95_latency_ms" else value >= target
        print(f"{'PASS' if passed else 'FAIL'} | {key:<24} {shown:>10} | target {target}")

    if extra["failures"]:
        print(f"\n{len(extra['failures'])} failure(s):")
        for failure in extra["failures"]:
            print(f"  - {failure}")

    if args.report:
        REPORT.write_text(render_report(metrics, extra, mode), encoding="utf-8")
        print(f"\nWrote {REPORT.relative_to(PROJECT_ROOT)}")

    return 0 if not extra["failures"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
