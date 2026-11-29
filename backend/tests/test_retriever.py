from __future__ import annotations

import pytest

from app.config import is_allowed_url
from app.rag.context import citation_map, first_citation_url, format_context
from app.rag.retriever import (
    Retriever,
    detect_fact_type,
    detect_scheme,
    lexical_overlap,
    normalize_query,
)


@pytest.fixture(scope="module")
def retriever() -> Retriever:
    return Retriever()


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("HDFC Large Cap Fund", "hdfc-large-cap"),
        ("large-cap expense ratio", "hdfc-large-cap"),
        ("flexi cap", "hdfc-flexi-cap"),
        ("hdfc equity fund", "hdfc-flexi-cap"),
        ("ELSS tax saver", "hdfc-elss"),
        ("tax saving fund", "hdfc-elss"),
        ("midcap", "hdfc-mid-cap"),
        ("HDFC Mutual Fund total AUM", "amc-hdfc"),
    ],
)
def test_detect_scheme_aliases(question: str, expected: str) -> None:
    assert detect_scheme(question) == expected


def test_detect_scheme_ambiguous() -> None:
    assert detect_scheme("compare large cap and mid cap") == "ambiguous"


def test_detect_scheme_none_for_unrelated() -> None:
    assert detect_scheme("what is the weather today") is None


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("ELSS lock-in period", "lock_in"),
        ("exit load of HDFC ELSS", "exit_load"),
        ("expense ratio HDFC Flexi Cap", "expense_ratio"),
        ("minimum SIP HDFELSS", "min_sip"),
        ("minimum lumpsum HDFC Large Cap", "min_lumpsum"),
        ("risk level HDFC Mid Cap", "riskometer"),
        ("benchmark HDFC Mid Cap", "benchmark"),
        ("fund size HDFC Flexi Cap", "scheme_basics"),
        ("incorporation date of HDFC Mutual Fund", "general"),
        ("how to download capital gains statement", "statement_download"),
    ],
)
def test_detect_fact_type(question: str, expected: str) -> None:
    assert detect_fact_type(question) == expected


def test_normalize_query_removes_punctuation() -> None:
    assert normalize_query("  What's the Exit-Load??  ") == "whats the exit load"


def test_lexical_overlap_is_bounded() -> None:
    score = lexical_overlap("expense ratio flexi cap", "Expense ratio: 0.74% (Flexi Cap)")
    assert 0.0 < score <= 1.0
    assert lexical_overlap("xqz", "abc") == 0.0


def test_elss_lock_in_returns_elss_lock_chunk(retriever: Retriever) -> None:
    result = retriever.retrieve("ELSS lock-in")

    assert result.hits
    assert result.scheme_id == "hdfc-elss"
    assert result.fact_type == "lock_in"
    assert result.hits[0].scheme_id == "hdfc-elss"
    assert result.hits[0].fact_type == "lock_in"
    assert "3 years" in result.hits[0].text
    assert not result.below_threshold


def test_expense_ratio_flexi_cap_returns_flexi_chunk(retriever: Retriever) -> None:
    result = retriever.retrieve("expense ratio HDFC Flexi Cap")

    assert result.hits[0].scheme_id == "hdfc-flexi-cap"
    assert result.hits[0].fact_type == "expense_ratio"
    assert "0.74%" in result.hits[0].text


def test_out_of_scope_scheme_returns_below_threshold(retriever: Retriever) -> None:
    result = retriever.retrieve("expense ratio of HDFC Small Cap Fund")

    assert result.is_empty
    assert result.below_threshold
    assert result.not_found_reason == "out_of_scope"


def test_statement_query_short_circuits(retriever: Retriever) -> None:
    result = retriever.retrieve("how to download capital gains statement")

    assert result.is_empty
    assert result.not_found_reason == "statement_download"


def test_performance_query_short_circuits(retriever: Retriever) -> None:
    result = retriever.retrieve("HDFC Mid Cap 3 year returns")

    assert result.is_empty
    assert result.not_found_reason == "performance"


def test_missing_scheme_for_fact_asks_to_clarify(retriever: Retriever) -> None:
    result = retriever.retrieve("what is the expense ratio?")

    assert result.needs_clarification
    assert result.not_found_reason == "clarify"
    assert result.is_empty


def test_context_blocks_have_one_url_and_a_date(retriever: Retriever) -> None:
    result = retriever.retrieve("exit load HDFC ELSS")
    context = format_context(result)

    block = context.split("\n\n")[0]
    assert block.startswith("[S1] scheme: ")
    assert block.count("http") == 1
    assert "updated: 2026-11-29" in block
    assert "Nil" in block

    citations = citation_map(result)
    assert set(citations) == {f"S{i}" for i in range(1, len(result.hits) + 1)}
    assert is_allowed_url(citations["S1"]["url"])
    assert first_citation_url(result) == citations["S1"]["url"]
