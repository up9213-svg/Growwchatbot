from __future__ import annotations

import pytest

from app.config import CORPUS_PAGES, assert_allowed_url, get_corpus_page, is_allowed_url


def test_corpus_has_exactly_five_pages() -> None:
    assert len(CORPUS_PAGES) == 5


def test_corpus_urls_are_unique() -> None:
    urls = [page.url for page in CORPUS_PAGES]
    assert len(urls) == len(set(urls))


def test_corpus_contains_four_schemes_and_one_amc() -> None:
    page_types = [page.page_type for page in CORPUS_PAGES]
    assert page_types.count("amc") == 1
    assert page_types.count("scheme") == 4


def test_allowlist_accepts_a_known_url() -> None:
    page = assert_allowed_url("https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth")
    assert page.scheme_id == "hdfc-mid-cap"


def test_allowlist_accepts_trailing_slash_and_case() -> None:
    page = get_corpus_page("HTTPS://GROWW.IN/mutual-funds/hdfc-mid-cap-fund-direct-growth/")
    assert page is not None
    assert page.scheme_id == "hdfc-mid-cap"


def test_allowlist_rejects_internal_groww_link() -> None:
    assert not is_allowed_url("https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth")


def test_allowlist_rejects_lookalike_host() -> None:
    assert not is_allowed_url("https://groww.in.evil.example/mutual-funds/hdfc-mid-cap-fund-direct-growth")


def test_assert_allowed_url_raises_for_unknown_url() -> None:
    with pytest.raises(ValueError):
        assert_allowed_url("https://example.com/not-in-corpus")
