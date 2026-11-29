"""Output checks applied to every generated answer before it reaches the UI."""

from __future__ import annotations

import re

from app.config import CORPUS_PAGES, get_settings, is_allowed_url
from app.generation.models import AnswerPayload
from app.guardrails.intent import detect_advice, detect_performance
from app.guardrails.pii import detect_pii
from app.rag.retriever import RetrievalResult

CORPUS_URLS = frozenset(page.url for page in CORPUS_PAGES)
DECIMAL_PATTERN = re.compile(r"\b(\d+)\.(\d+)\b")
SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+")
BENCHMARK_NAME = re.compile(r"\btotal\s+return\s+index\b", re.IGNORECASE)


def sentence_count(text: str) -> int:
    body_lines = [
        line
        for line in text.splitlines()
        if not line.lower().startswith(("source:", "last updated from sources:", "last updated:"))
    ]
    body = DECIMAL_PATTERN.sub(r"\1@\2", " ".join(body_lines))
    return len([part for part in SENTENCE_PATTERN.split(body) if part.strip()])


def validate_payload(payload: AnswerPayload, retrieval: RetrievalResult) -> list[str]:
    errors: list[str] = []
    settings = get_settings()

    if not payload.kind:
        errors.append("missing kind")
    elif payload.kind not in {"fact", "not_found"}:
        # Refusal/performance/pii/clarify copy is template-owned, not model-owned.
        errors.append("unsupported answer kind from generation")
    if not payload.answer.strip():
        errors.append("empty answer")

    allowed_urls = set(CORPUS_URLS) | {
        settings.educational_url,
        settings.factsheet_url,
    }
    if payload.citation_url not in allowed_urls and not is_allowed_url(payload.citation_url):
        errors.append("citation URL is outside the allowlist")
    if payload.kind == "fact" and payload.citation_url not in CORPUS_URLS:
        errors.append("factual answers must cite a corpus page")
    if not payload.citation_title.strip():
        errors.append("missing citation title")

    if sentence_count(payload.answer) > settings.max_answer_sentences:
        errors.append("answer exceeds the sentence limit")
    if len(payload.answer) > 600:
        errors.append("answer exceeds 600 characters")

    if detect_pii(payload.answer).detected:
        errors.append("answer echoes personal information")

    if payload.kind == "fact":
        if detect_advice(payload.answer):
            errors.append("factual answer contains advice language")
        # "NIFTY 500 Total Return Index" is a benchmark name, not a return claim.
        answer_without_benchmark = BENCHMARK_NAME.sub(" ", payload.answer)
        if detect_performance(answer_without_benchmark):
            errors.append("factual answer contains performance language")

        hit_ids = {hit.chunk_id for hit in retrieval.hits}
        if not payload.used_chunk_ids:
            errors.append("factual answer has no used chunk IDs")
        if any(chunk_id not in hit_ids for chunk_id in payload.used_chunk_ids):
            errors.append("used chunk ID is not in the retrieved context")

        used_values = [
            hit.value
            for hit in retrieval.hits
            if hit.chunk_id in payload.used_chunk_ids and hit.value
        ]
        if used_values and not any(
            value.lower() in payload.answer.lower() for value in used_values
        ):
            errors.append("published value is absent from the answer")

    return errors
