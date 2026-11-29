"""Generate a validated, grounded answer from retrieval results."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache

from groq import Groq

from app.config import CORPUS_PAGES, get_settings
from app.generation.models import AnswerPayload
from app.generation.prompts import SYSTEM_PROMPT, build_user_prompt
from app.generation.templates import not_found
from app.guardrails.validators import validate_payload
from app.rag.context import citation_map, first_citation_url, format_context
from app.rag.retriever import RetrievalResult
from app.utils.sources import AMC_URL, latest_source_date

JSON_OBJECT = re.compile(r"\{[\s\S]*\}")

# Benign aliases a model may use despite the prompt's exact-kind instruction.
# Template-owned kinds (refusal/pii/performance/clarify) are never mapped.
KIND_ALIASES = {"answer": "fact", "factual": "fact"}


@dataclass
class GenerationResult:
    payload: AnswerPayload
    llm_used: bool = False
    validation_failures: tuple[str, ...] = field(default_factory=tuple)


@lru_cache(maxsize=1)
def _get_client() -> Groq:
    settings = get_settings()
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set")
    return Groq(api_key=settings.groq_api_key)


def _parse_json(content: str) -> dict:
    match = JSON_OBJECT.search(content)
    if not match:
        raise ValueError("LLM response contained no JSON object")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("LLM response JSON was not an object")
    return data


def _normalize_generated(payload: AnswerPayload, retrieval: RetrievalResult) -> None:
    """Repair two known model output quirks before validation.

    The prompt uses compact ``[S1]`` labels to save tokens, so a model may return
    ``S1`` instead of the real chunk ID. It may also call a fact an ``answer``.
    Both are mapped deterministically; unknown IDs and template-owned kinds are
    left untouched so validation can still reject them.
    """

    payload.kind = KIND_ALIASES.get(payload.kind, payload.kind)
    mapping = citation_map(retrieval)
    resolved = [
        mapping[item]["chunk_id"] if item in mapping else item
        for item in payload.used_chunk_ids
    ]
    payload.used_chunk_ids = list(dict.fromkeys(resolved))


def _not_found_payload(retrieval: RetrievalResult) -> AnswerPayload:
    top = retrieval.hits[0] if retrieval.hits else None
    url = first_citation_url(retrieval) or AMC_URL
    return AnswerPayload(
        kind="not_found",
        answer=not_found(url),
        citation_url=url,
        citation_title=top.page_title if top else CORPUS_PAGES[0].scheme_name,
        last_updated=top.fetched_at[:10] if top else latest_source_date(),
    )


def _extractive_payload(retrieval: RetrievalResult) -> AnswerPayload | None:
    top = retrieval.hits[0] if retrieval.hits else None
    if top is None or top.chunk_type != "fact" or not top.value:
        return None
    if retrieval.fact_type and top.fact_type != retrieval.fact_type:
        # AMC-level facts are deliberately typed `general`; questions about
        # AUM/incorporation map to `scheme_basics` in the query rules.
        if not (top.scheme_id == "amc-hdfc" and top.fact_type == "general"):
            return None

    body = top.text.split(" — ", 1)[-1]
    parts = [part.strip() for part in body.split(":")]
    # "Minimum investments: Minimum SIP: ₹100" -> label "Minimum SIP";
    # "Expense ratio: 0.74%" -> label "Expense ratio".
    label = parts[-2] if len(parts) >= 3 else parts[0]
    label = label or top.section or "Value"
    answer = f"{label} for {top.scheme_name} is {top.value}."
    return AnswerPayload(
        kind="fact",
        answer=answer,
        citation_url=top.source_url,
        citation_title=top.page_title,
        last_updated=top.fetched_at[:10],
        used_chunk_ids=[top.chunk_id],
    )


def _call_llm(
    question: str,
    retrieval: RetrievalResult,
    validation_errors: tuple[str, ...] = (),
) -> dict:
    settings = get_settings()
    client = _get_client()
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_user_prompt(
                    question,
                    format_context(retrieval),
                    scheme_id=retrieval.scheme_id,
                    fact_type=retrieval.fact_type,
                    validation_errors=validation_errors,
                ),
            },
        ],
        temperature=0.1,
        top_p=0.9,
        max_tokens=350,
        response_format={"type": "json_object"},
    )
    return _parse_json(response.choices[0].message.content)


def generate(question: str, retrieval: RetrievalResult) -> GenerationResult:
    """Return a validated answer; fall back safely on any failure."""

    if retrieval.below_threshold or retrieval.is_empty:
        fallback = _not_found_payload(retrieval)
        return GenerationResult(fallback, validation_failures=("retrieval below threshold",))

    extractive = _extractive_payload(retrieval)
    if extractive is not None and not validate_payload(extractive, retrieval):
        return GenerationResult(extractive)

    all_errors: tuple[str, ...] = ()
    for attempt in range(2):
        try:
            data = _call_llm(question, retrieval, all_errors)
            payload = AnswerPayload.from_dict(data)
            _normalize_generated(payload, retrieval)
            errors = tuple(validate_payload(payload, retrieval))
            if not errors:
                return GenerationResult(payload, llm_used=True)
            all_errors = errors
        except Exception as exc:  # noqa: BLE001 - never surface backend errors to the user
            all_errors = (f"generation attempt {attempt + 1} failed: {type(exc).__name__}",)

    if extractive is not None:
        return GenerationResult(extractive, validation_failures=all_errors)

    return GenerationResult(_not_found_payload(retrieval), validation_failures=all_errors)
