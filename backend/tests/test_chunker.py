from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config import CORPUS_PAGES, PROJECT_ROOT, is_allowed_url
from app.rag.chunker import (
    MAX_TOKENS,
    build_chunks,
    extract_facts,
    is_excluded_section,
    redact_contacts,
    rows_for_page,
    split_section,
    write_chunks_jsonl,
)
from app.rag.loader import PAGES_JSONL, snapshot_paths
from app.rag.parser import ParsedPage, Table, parse_page


def scheme_page(page_id: str):
    return next(page for page in CORPUS_PAGES if page.page_id == page_id)


def parsed_from_snapshot(page_id: str) -> ParsedPage:
    page = scheme_page(page_id)
    html_path, _ = snapshot_paths(page)
    return parse_page(html_path.read_text(encoding="utf-8", errors="replace"))


def test_extract_facts_elss_exit_load_and_lock_in() -> None:
    page = scheme_page("hdfc-elss")
    facts = extract_facts(page, "Expense ratio 1.18% Exit load Nil 3Y Lock-in rated Very High risk")
    by_type = {fact.fact_type: fact.value for fact in facts}

    assert by_type["exit_load"] == "Nil"
    assert by_type["lock_in"] == "3 years"
    assert by_type["expense_ratio"] == "1.18%"


def test_extract_facts_prefers_specific_exit_load() -> None:
    page = scheme_page("hdfc-mid-cap")
    facts = extract_facts(
        page,
        "A fee payable to a mutual fund house for exiting a fund. Exit load of 1% if redeemed within 1 year.",
    )
    exit_loads = [fact.value for fact in facts if fact.fact_type == "exit_load"]

    assert exit_loads == ["1% if redeemed within 1 year"]


def test_extract_facts_amc() -> None:
    page = scheme_page("amc-hdfc")
    facts = extract_facts(
        page,
        "Key information about HDFC Mutual Fund AMC Incorporation Date 10 Dec 1999 "
        "Total AUM (as of end of last quarter) ₹9,33,671.14 Cr",
    )
    values = {fact.label: fact.value for fact in facts}

    assert values["Total AUM"] == "₹9,33,671.14 Cr"
    assert values["Incorporation date"] == "10 Dec 1999"


def test_is_excluded_section() -> None:
    assert is_excluded_section("Historic returns")
    assert is_excluded_section("HDFC Mid Cap Fund Direct Growth") is False
    assert is_excluded_section("About HDFC Large Cap Fund Direct Growth")
    assert is_excluded_section("Key information about HDFC Mutual Fund") is False
    assert is_excluded_section("Exit Load")
    assert is_excluded_section("DM Dhruv Muchhal Jun 2023 - Present View details")


def test_redact_contacts() -> None:
    text = "Phone 022 – 66316333 E-mail someone@example.com"
    redacted = redact_contacts(text)

    assert "022" not in redacted
    assert "someone@example.com" not in redacted
    assert "[phone]" in redacted
    assert "[email]" in redacted


def test_split_section_keeps_initials_together() -> None:
    pieces = split_section(
        "The registered office is at H. T. Parekh Marg. Mumbai 400020 is the city."
    )
    assert any("H. T. Parekh Marg" in piece for piece in pieces)


def test_rows_for_page_keeps_only_own_scheme() -> None:
    page = scheme_page("hdfc-flexi-cap")
    table = Table(
        headers=("", "Name", "1Y", "3Y", "Fund Size(Cr)"),
        rows=(
            ("", "ITI Flexi Cap Fund Direct Growth", "+15%", "+19%", "1,620.64"),
            ("", "HDFC Flexi Cap Direct Plan Growth", "+5%", "+17%", "1,10,441.27"),
        ),
    )
    rows = rows_for_page(page, table)

    assert len(rows) == 1
    assert "HDFC" in rows[0][1]

    assert rows_for_page(scheme_page("amc-hdfc"), table) == []


def test_build_chunks_are_self_describing_and_bounded() -> None:
    page = scheme_page("hdfc-elss")
    parsed = parsed_from_snapshot("hdfc-elss")
    chunks = build_chunks(page, parsed, fetched_at="2026-11-29T00:00:00Z", page_title="ELSS")

    assert chunks
    assert all(chunk.text.startswith(page.scheme_name + " — ") for chunk in chunks)
    assert all(chunk.token_count <= MAX_TOKENS for chunk in chunks)
    assert all(chunk.source_url == page.url for chunk in chunks)
    assert all(is_allowed_url(chunk.source_url) for chunk in chunks)

    values = {chunk.value for chunk in chunks if chunk.chunk_type == "fact"}
    assert "Nil" in values
    assert "3 years" in values


def test_chunks_contain_no_performance_or_contact_data() -> None:
    all_text: list[str] = []
    for page in CORPUS_PAGES:
        parsed = parsed_from_snapshot(page.page_id)
        chunks = build_chunks(
            page, parsed, fetched_at="2026-11-29T00:00:00Z", page_title=parsed.title
        )
        all_text.extend(chunk.text for chunk in chunks)

    joined = "\n".join(all_text).lower()
    for forbidden in (
        "annualized returns",
        "historic returns",
        "fund returns",
        "+ 5.12 %",
        "phone 022",
        "@",
    ):
        assert forbidden not in joined


def test_write_chunks_jsonl_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.rag.chunker as chunker

    target = tmp_path / "chunks.jsonl"
    monkeypatch.setattr(chunker, "CHUNKS_JSONL", target)

    page = scheme_page("hdfc-large-cap")
    parsed = parsed_from_snapshot("hdfc-large-cap")
    chunks = build_chunks(page, parsed, fetched_at="2026-11-29T00:00:00Z", page_title="Large")

    assert write_chunks_jsonl(chunks) == target
    rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == len(chunks)
    assert rows[0]["source_url"] == page.url


def test_pages_jsonl_and_chunks_jsonl_are_present() -> None:
    assert PAGES_JSONL.exists()
    chunks_path = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"
    assert chunks_path.exists()

    rows = [json.loads(line) for line in chunks_path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) >= 40
    assert {row["page_id"] for row in rows} == {page.page_id for page in CORPUS_PAGES}
