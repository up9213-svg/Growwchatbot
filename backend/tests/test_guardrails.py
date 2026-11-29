from __future__ import annotations

import pytest

from app.config import CORPUS_PAGES
from app.generation.models import AnswerPayload
from app.guardrails.intent import detect_advice, detect_performance
from app.guardrails.pii import detect_pii
from app.guardrails.validators import sentence_count, validate_payload
from app.rag.retriever import RetrievalHit, RetrievalResult

ELSS = CORPUS_PAGES[3]


def make_hit(**overrides: object) -> RetrievalHit:
    values: dict = {
        "chunk_id": "hdfc-elss::exit_load::002",
        "scheme_id": "hdfc-elss",
        "scheme_name": ELSS.scheme_name,
        "section": "Exit load",
        "fact_type": "exit_load",
        "chunk_type": "fact",
        "text": f"{ELSS.scheme_name} — Exit load: Nil",
        "value": "Nil",
        "source_url": ELSS.url,
        "page_title": ELSS.scheme_name,
        "fetched_at": "2026-11-29T06:01:50Z",
        "cosine_similarity": 0.9,
        "lexical_overlap": 0.5,
        "score": 0.8,
    }
    values.update(overrides)
    return RetrievalHit(**values)


def make_result(*hits: RetrievalHit, **overrides: object) -> RetrievalResult:
    values: dict = {
        "hits": tuple(hits),
        "top_score": 0.8 if hits else 0.0,
        "below_threshold": not hits,
        "scheme_id": "hdfc-elss" if hits else None,
        "fact_type": "exit_load" if hits else None,
        "ambiguous": False,
        "needs_clarification": False,
        "not_found_reason": None if hits else "below_threshold",
    }
    values.update(overrides)
    return RetrievalResult(**values)


def make_payload(**overrides: object) -> AnswerPayload:
    values: dict = {
        "kind": "fact",
        "answer": "Exit load for HDFC ELSS Tax Saver Fund Direct Plan Growth is Nil.",
        "citation_url": ELSS.url,
        "citation_title": ELSS.scheme_name,
        "last_updated": "2026-11-29",
        "used_chunk_ids": ["hdfc-elss::exit_load::002"],
    }
    values.update(overrides)
    return AnswerPayload(**values)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("My PAN is ABCDE1234F", "pan"),
        ("Aadhaar 1234 5678 9012", "aadhaar"),
        ("call me on 9876543210", "phone"),
        ("email me at test.person@example.com", "email"),
        ("my otp is 123456", "otp"),
        ("my account number is 1234567890", "account_number"),
    ],
)
def test_pii_detection_returns_category_only(text: str, category: str) -> None:
    result = detect_pii(text)

    assert result.detected
    assert result.category == category


def test_pii_detection_ignores_normal_question() -> None:
    assert not detect_pii("What is the exit load of HDFC ELSS?").detected


@pytest.mark.parametrize(
    "question",
    [
        "Should I buy HDFC Mid Cap?",
        "Can you recommend a fund?",
        "Which fund should I choose?",
        "Is HDFC Flexi Cap good for my portfolio?",
        "Is HDFC Flexi Cap a good investment for me?",
        "What is worth it for a 5 year horizon?",
    ],
)
def test_advice_intent(question: str) -> None:
    assert detect_advice(question)


@pytest.mark.parametrize(
    "question",
    [
        "What is the expense ratio of HDFC Flexi Cap?",
        "What is the exit load if I sell within 1 year?",
        "How do I redeem after the lock-in period?",
    ],
)
def test_factual_sell_is_not_advice(question: str) -> None:
    assert not detect_advice(question)


@pytest.mark.parametrize(
    "question",
    [
        "HDFC Mid Cap 3 year returns",
        "What is the CAGR?",
        "Show me historical performance",
        "Compare HDFC funds",
    ],
)
def test_performance_intent(question: str) -> None:
    assert detect_performance(question)


def test_performance_intent_ignores_facts() -> None:
    assert not detect_performance("Exit load HDFC ELSS")


def test_sentence_count_handles_decimals_and_date_lines() -> None:
    text = "Expense ratio is 0.74%. It is published on the page.\nLast updated from sources: 2026-11-29"
    assert sentence_count(text) == 2


def test_valid_payload_has_no_errors() -> None:
    assert validate_payload(make_payload(), make_result(make_hit())) == []


def test_validator_rejects_off_allowlist_citation() -> None:
    payload = make_payload(citation_url="https://example.com/page")
    assert "citation URL is outside the allowlist" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_requires_corpus_url_for_facts() -> None:
    payload = make_payload(citation_url="https://investor.sebi.gov.in/")
    errors = validate_payload(payload, make_result(make_hit()))
    assert "factual answers must cite a corpus page" in errors


def test_validator_limits_sentences() -> None:
    payload = make_payload(answer="One. Two. Three. Four.")
    assert "answer exceeds the sentence limit" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_rejects_advice_in_fact_answer() -> None:
    payload = make_payload(answer="You should buy this fund because it is good.")
    assert "factual answer contains advice language" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_allows_portfolio_in_published_objective() -> None:
    payload = make_payload(
        answer=(
            "The scheme seeks to generate capital appreciation / income from a portfolio, "
            "predominantly invested in equity & equity related instruments."
        )
    )
    assert "factual answer contains advice language" not in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_still_rejects_personal_portfolio_advice() -> None:
    payload = make_payload(answer="Consider adding this scheme to your portfolio.")
    assert "factual answer contains advice language" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_rejects_pii_echo() -> None:
    payload = make_payload(answer="Your PAN ABCDE1234F is recorded.")
    assert "answer echoes personal information" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_requires_grounded_chunk_ids() -> None:
    payload = make_payload(used_chunk_ids=[])
    assert "factual answer has no used chunk IDs" in validate_payload(
        payload, make_result(make_hit())
    )

    payload = make_payload(used_chunk_ids=["not-a-real-chunk"])
    assert "used chunk ID is not in the retrieved context" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_requires_published_value_in_answer() -> None:
    payload = make_payload(answer="There is no exit load information available.")
    assert "published value is absent from the answer" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_rejects_long_answer() -> None:
    payload = make_payload(answer="word " * 150)
    assert "answer exceeds 600 characters" in validate_payload(
        payload, make_result(make_hit())
    )


def test_validator_rejects_model_owned_template_kinds() -> None:
    payload = make_payload(kind="refusal")
    assert "unsupported answer kind from generation" in validate_payload(
        payload, make_result(make_hit())
    )
