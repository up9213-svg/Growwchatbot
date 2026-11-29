"""POST /api/chat — the single stateless, facts-only answer endpoint.

Guardrail order: length (Pydantic) → PII → advice → performance → retrieval
→ clarify/not-found short-circuits → generation → output validation.
"""

from __future__ import annotations

import re
import time
import uuid
from functools import lru_cache

from fastapi import APIRouter

from app.config import CORPUS_PAGES, get_settings
from app.generation.generator import generate
from app.generation.models import AnswerPayload
from app.generation.templates import (
    clarify as clarify_copy,
)
from app.generation.templates import (
    not_found as not_found_copy,
)
from app.generation.templates import (
    performance as performance_copy,
)
from app.generation.templates import (
    pii as pii_copy,
)
from app.generation.templates import (
    refusal as refusal_copy,
)
from app.guardrails.intent import detect_advice, detect_performance
from app.guardrails.pii import detect_pii
from app.guardrails.validators import validate_payload
from app.rag.context import first_citation_url
from app.rag.retriever import Retriever, RetrievalResult
from app.schemas import ChatRequest, ChatResponse, Citation
from app.utils.logging import log_answer
from app.utils.sources import AMC_URL, latest_source_date

router = APIRouter()

AMC_TITLE = CORPUS_PAGES[0].scheme_name
SEBI_TITLE = "SEBI Investor Education"
FACTSHEET_TITLE = "HDFC AMC Factsheet"


@lru_cache(maxsize=1)
def _get_retriever() -> Retriever:
    # Embedding model loading stays lazy inside Embedder, so app import is fast.
    return Retriever()


def _strip_inline_url(text: str, url: str) -> str:
    """Keep the copy deck's link in one place: the citation card."""

    cleaned = text.replace(url, "")
    cleaned = re.sub(r"\s*:\s*\.?\s*$", "", cleaned).strip()
    if cleaned and cleaned[-1] not in ".?!":
        cleaned += "."
    return cleaned


def _template_payload(kind: str, answer: str, url: str, title: str) -> AnswerPayload:
    return AnswerPayload(
        kind=kind,
        answer=answer,
        citation_url=url,
        citation_title=title,
        last_updated=latest_source_date(),
    )


def _respond(
    payload: AnswerPayload,
    *,
    request_id: str,
    started: float,
    retrieval: RetrievalResult | None = None,
    llm_used: bool = False,
    validation_failures: tuple[str, ...] = (),
    pii_category: str | None = None,
) -> ChatResponse:
    scheme = retrieval.scheme_id if retrieval else None
    fact_type = retrieval.fact_type if retrieval else None
    if payload.kind != "fact" and retrieval is not None and retrieval.is_empty:
        scheme = None
        fact_type = None

    answer = payload.answer
    if payload.kind != "fact" and payload.citation_url:
        answer = _strip_inline_url(answer, payload.citation_url)

    log_answer(
        request_id=request_id,
        kind=payload.kind,
        scheme=scheme,
        fact_type=fact_type,
        top_score=retrieval.top_score if retrieval else 0.0,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        llm_used=llm_used,
        validation_failures=validation_failures,
        pii_category=pii_category,
    )

    return ChatResponse(
        kind=payload.kind,  # type: ignore[arg-type]  # guarded by AnswerKind
        answer=answer,
        citation=Citation(title=payload.citation_title, url=payload.citation_url),
        last_updated=payload.last_updated or latest_source_date(),
        scheme=scheme,
        fact_type=fact_type,
        request_id=request_id,
    )


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    started = time.perf_counter()
    request_id = "req_" + uuid.uuid4().hex[:12]
    message = request.message.strip()
    settings = get_settings()

    # 1. PII — never retrieve, never call the LLM, never log the value.
    pii_result = detect_pii(message)
    if pii_result.detected:
        payload = _template_payload("pii", pii_copy(), AMC_URL, AMC_TITLE)
        return _respond(
            payload,
            request_id=request_id,
            started=started,
            pii_category=pii_result.category,
        )

    # 2. Advice / 3. Performance — template responses with one approved link.
    if detect_advice(message):
        payload = _template_payload(
            "refusal", refusal_copy(), settings.educational_url, SEBI_TITLE
        )
        return _respond(payload, request_id=request_id, started=started)

    if detect_performance(message):
        payload = _template_payload(
            "performance", performance_copy(), settings.factsheet_url, FACTSHEET_TITLE
        )
        return _respond(payload, request_id=request_id, started=started)

    # 4. Retrieval.
    retrieval = _get_retriever().retrieve(message)
    reason = retrieval.not_found_reason

    # 5. Deterministic short-circuits from retrieval understanding.
    if reason in {"ambiguous", "clarify"} or retrieval.needs_clarification:
        payload = _template_payload("clarify", clarify_copy(), AMC_URL, AMC_TITLE)
        return _respond(payload, request_id=request_id, started=started, retrieval=retrieval)

    if reason == "performance":
        payload = _template_payload(
            "performance", performance_copy(), settings.factsheet_url, FACTSHEET_TITLE
        )
        return _respond(payload, request_id=request_id, started=started, retrieval=retrieval)

    if reason in {"out_of_scope", "statement_download"} and retrieval.is_empty:
        url = first_citation_url(retrieval) or AMC_URL
        payload = _template_payload("not_found", not_found_copy(url), url, AMC_TITLE)
        return _respond(payload, request_id=request_id, started=started, retrieval=retrieval)

    # 6. Generation (extractive first, LLM only when needed).
    generation = generate(message, retrieval)
    payload = generation.payload

    # 7. Output validation — belt and braces after the generator's own pass.
    errors = validate_payload(payload, retrieval)
    if errors and payload.kind == "fact":
        payload = _template_payload(
            "not_found", not_found_copy(AMC_URL), AMC_URL, AMC_TITLE
        )
        errors = ("output validation failed",)

    return _respond(
        payload,
        request_id=request_id,
        started=started,
        retrieval=retrieval,
        llm_used=generation.llm_used,
        validation_failures=tuple(errors) + generation.validation_failures,
    )
