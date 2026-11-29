from __future__ import annotations

import json

import pytest

from app.config import CORPUS_PAGES, CorpusPage
from app.rag import loader
from app.rag.loader import (
    PageRecord,
    extract_title,
    fetch_page,
    load_cached,
    sha256_hex,
)


def test_sha256_hex_known_value() -> None:
    assert (
        sha256_hex(b"abc")
        == "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_extract_title_strips_whitespace() -> None:
    html = "<html><head><title>  HDFC Mid Cap Fund  </title></head></html>"
    assert extract_title(html) == "HDFC Mid Cap Fund"


def test_extract_title_missing_returns_empty() -> None:
    assert extract_title("<html><body>no title</body></html>") == ""


def test_fetch_page_rejects_non_allowlisted_url() -> None:
    page = CorpusPage(
        page_id="outside",
        scheme_id="outside",
        scheme_name="Outside",
        page_type="scheme",
        category="Test",
        url="https://example.com/not-in-corpus",
    )
    with pytest.raises(ValueError):
        fetch_page(page)


def test_page_record_roundtrip() -> None:
    record = PageRecord(
        page_id="hdfc-mid-cap",
        scheme_id="hdfc-mid-cap",
        scheme_name="HDFC Mid Cap Fund Direct Growth",
        amc="HDFC Mutual Fund",
        page_type="scheme",
        category="Mid Cap",
        url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        title="HDFC Mid Cap Fund Direct Growth",
        fetched_at="2026-11-29T10:00:00Z",
        http_status=200,
        content_hash=sha256_hex(b"<html></html>"),
        raw_path="data/raw/hdfc-mid-cap.html",
        final_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        byte_size=13,
    )
    assert PageRecord(**record.to_dict()) == record


def test_load_cached_roundtrip(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loader, "RAW_DIR", tmp_path)
    page = CORPUS_PAGES[1]
    html = b"<html><head><title>HDFC Large Cap</title></head></html>"
    (tmp_path / f"{page.page_id}.html").write_bytes(html)

    record = PageRecord(
        page_id=page.page_id,
        scheme_id=page.scheme_id,
        scheme_name=page.scheme_name,
        amc="HDFC Mutual Fund",
        page_type=page.page_type,
        category=page.category,
        url=page.url,
        title="HDFC Large Cap",
        fetched_at="2026-11-29T10:00:00Z",
        http_status=200,
        content_hash=sha256_hex(html),
        raw_path=f"data/raw/{page.page_id}.html",
        final_url=page.url,
        byte_size=len(html),
    )
    (tmp_path / f"{page.page_id}.meta.json").write_text(
        json.dumps(record.to_dict()), encoding="utf-8"
    )

    cached = load_cached(page)
    assert cached == record


def test_load_cached_rejects_hash_mismatch(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loader, "RAW_DIR", tmp_path)
    page = CORPUS_PAGES[1]
    (tmp_path / f"{page.page_id}.html").write_bytes(b"<html>changed</html>")

    record = PageRecord(
        page_id=page.page_id,
        scheme_id=page.scheme_id,
        scheme_name=page.scheme_name,
        amc="HDFC Mutual Fund",
        page_type=page.page_type,
        category=page.category,
        url=page.url,
        title="HDFC Large Cap",
        fetched_at="2026-11-29T10:00:00Z",
        http_status=200,
        content_hash=sha256_hex(b"<html>original</html>"),
        raw_path=f"data/raw/{page.page_id}.html",
        final_url=page.url,
        byte_size=20,
    )
    (tmp_path / f"{page.page_id}.meta.json").write_text(
        json.dumps(record.to_dict()), encoding="utf-8"
    )

    assert load_cached(page) is None
