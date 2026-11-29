from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import chat as chat_module
from app.config import CORPUS_PAGES, get_settings
from app.generation import generator
from app.guardrails.validators import sentence_count
from app.main import app
from app.rag.retriever import RetrievalHit, RetrievalResult

client = TestClient(app)
settings = get_settings()
AMC = CORPUS_PAGES[0]
ELSS = CORPUS_PAGES[3]


def test_built_frontend_is_served_by_the_api_process() -> None:
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if not dist.is_dir():
        pytest.skip("frontend has not been built")

    response = client.get("/")
    assert response.status_code == 200
    assert "Groww MF FAQ (Demo)" in response.text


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


class FakeRetriever:
    def __init__(self, result: RetrievalResult) -> None:
        self.result = result

    def retrieve(self, query: str, **kwargs: object) -> RetrievalResult:
        return self.result


def use_retriever(monkeypatch: pytest.MonkeyPatch, result: RetrievalResult) -> None:
    monkeypatch.setattr(chat_module, "_get_retriever", lambda: FakeRetriever(result))


class FakeCompletions:
    def __init__(self, *, content: str | None = None, error: Exception | None = None) -> None:
        self.content = content
        self.error = error

    def create(self, **kwargs: object) -> object:
        if self.error is not None:
            raise self.error
        message = SimpleNamespace(content=self.content or "{}")
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def use_llm(
    monkeypatch: pytest.MonkeyPatch,
    *,
    payload: dict | None = None,
    error: Exception | None = None,
) -> None:
    content = json.dumps(payload) if payload is not None else "{}"
    fake = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions(content=content, error=error))
    )
    monkeypatch.setattr(generator, "_get_client", lambda: fake)


def ask(message: str):
    return client.post("/api/chat", json={"message": message})


def assert_valid_response(body: dict) -> None:
    assert body["kind"] in {
        "fact",
        "refusal",
        "performance",
        "pii",
        "not_found",
        "clarify",
    }
    assert body["citation"]["url"]
    assert sentence_count(body["answer"]) <= 3
    assert body["last_updated"]
    assert body["request_id"].startswith("req_")


def test_extractive_fact_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    use_retriever(monkeypatch, make_result(make_hit()))

    response = ask("exit load HDFC ELSS")
    assert response.status_code == 200
    body = response.json()
    assert_valid_response(body)

    assert body["kind"] == "fact"
    assert "Nil" in body["answer"]
    assert body["citation"]["url"] == ELSS.url
    assert body["citation"]["title"] == ELSS.scheme_name
    assert body["scheme"] == "hdfc-elss"
    assert body["fact_type"] == "exit_load"
    assert body["last_updated"] == "2026-11-29"


def test_nested_minimum_label_is_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    hit = make_hit(
        chunk_id="hdfc-elss::min_sip::003",
        fact_type="min_sip",
        section="Minimum investments",
        text=f"{ELSS.scheme_name} — Minimum investments: Minimum SIP: ₹500",
        value="₹500",
    )
    use_retriever(monkeypatch, make_result(hit, fact_type="min_sip"))

    body = ask("minimum SIP HDFC ELSS").json()
    assert body["kind"] == "fact"
    assert "Minimum SIP" in body["answer"]
    assert "₹500" in body["answer"]


def test_refusal_uses_sebi_link(monkeypatch: pytest.MonkeyPatch) -> None:
    use_retriever(monkeypatch, make_result(make_hit()))

    body = ask("Should I buy HDFC Mid Cap?").json()
    assert_valid_response(body)
    assert body["kind"] == "refusal"
    assert body["citation"]["url"] == settings.educational_url
    assert "advice" in body["answer"]


def test_pii_does_not_echo_value(monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    use_retriever(monkeypatch, make_result(make_hit()))
    caplog.set_level(logging.INFO, logger="groww_faq")

    response = ask("My PAN is ABCDE1234F")
    body = response.json()
    assert_valid_response(body)

    assert body["kind"] == "pii"
    assert body["citation"]["url"] == AMC.url
    assert "ABCDE1234F" not in body["answer"]
    assert "ABCDE1234F" not in caplog.text

    matching = [
        line for line in caplog.text.splitlines() if '"event": "chat_answer"' in line
    ]
    log_record = json.loads(matching[-1][matching[-1].index("{") :])
    assert log_record["kind"] == "pii"
    assert log_record["pii_category"] == "pan"
    assert "ABCDE1234F" not in json.dumps(log_record)


def test_performance_uses_factsheet_link(monkeypatch: pytest.MonkeyPatch) -> None:
    use_retriever(monkeypatch, make_result(make_hit()))

    body = ask("What are the 3 year returns?").json()
    assert_valid_response(body)
    assert body["kind"] == "performance"
    assert body["citation"]["url"] == settings.factsheet_url
    assert not any(character.isdigit() for character in body["answer"])


def test_not_found_out_of_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    use_retriever(
        monkeypatch,
        make_result(not_found_reason="out_of_scope", below_threshold=True),
    )

    body = ask("expense ratio HDFC Small Cap").json()
    assert_valid_response(body)
    assert body["kind"] == "not_found"
    assert body["citation"]["url"] in {page.url for page in CORPUS_PAGES}


def test_clarify_on_ambiguous_scheme(monkeypatch: pytest.MonkeyPatch) -> None:
    use_retriever(
        monkeypatch,
        make_result(
            not_found_reason="clarify",
            needs_clarification=True,
            below_threshold=True,
        ),
    )

    body = ask("what is the expense ratio?").json()
    assert_valid_response(body)
    assert body["kind"] == "clarify"
    assert body["citation"]["url"] == AMC.url
    assert "Which scheme" in body["answer"]


def test_generative_fact_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    hit = make_hit(
        chunk_id="hdfc-elss::fund-details-section",
        chunk_type="section",
        fact_type="scheme_basics",
        value=None,
        text=f"{ELSS.scheme_name} — Fund details: Category: ELSS. Benchmark: NIFTY 500 Total Return Index.",
        section="Fund details",
    )
    use_retriever(monkeypatch, make_result(hit, fact_type="scheme_basics"))
    use_llm(
        monkeypatch,
        payload={
            "kind": "fact",
            "answer": "HDFC ELSS Tax Saver Fund Direct Plan Growth is an ELSS fund benchmarked to NIFTY 500 Total Return Index.",
            "citation_url": ELSS.url,
            "citation_title": ELSS.scheme_name,
            "last_updated": "2026-11-29",
            "used_chunk_ids": [hit.chunk_id],
        },
    )

    body = ask("category and benchmark HDFC ELSS").json()
    assert_valid_response(body)
    assert body["kind"] == "fact"
    assert "NIFTY 500" in body["answer"]


def test_llm_kind_alias_and_context_label_are_normalized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The live model returned kind="answer" and used_chunk_ids=["S1"]."""

    hit = make_hit(
        chunk_id="hdfc-elss::investment-objective::011",
        chunk_type="section",
        fact_type="general",
        value=None,
        text=f"{ELSS.scheme_name} — Investment Objective: The scheme seeks long-term capital appreciation.",
        section="Investment Objective",
    )
    use_retriever(monkeypatch, make_result(hit, fact_type=None))
    use_llm(
        monkeypatch,
        payload={
            "kind": "answer",
            "answer": "The scheme seeks long-term capital appreciation.",
            "citation_url": ELSS.url,
            "citation_title": ELSS.scheme_name,
            "last_updated": "2026-11-29",
            "used_chunk_ids": ["S1"],
        },
    )

    body = ask("investment objective HDFC ELSS").json()
    assert_valid_response(body)
    assert body["kind"] == "fact"
    assert body["citation"]["url"] == ELSS.url


def test_llm_failure_falls_back_to_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    hit = make_hit(chunk_type="section", value=None)
    use_retriever(monkeypatch, make_result(hit))
    use_llm(monkeypatch, error=RuntimeError("no network"))

    body = ask("tell me about HDFC ELSS").json()
    assert_valid_response(body)
    assert body["kind"] == "not_found"


def test_off_allowlist_llm_citation_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    hit = make_hit(chunk_type="section", value=None)
    use_retriever(monkeypatch, make_result(hit))
    use_llm(
        monkeypatch,
        payload={
            "kind": "fact",
            "answer": "This came from a blog.",
            "citation_url": "https://example.com/blog",
            "citation_title": "Blog",
            "last_updated": "2026-11-29",
            "used_chunk_ids": [hit.chunk_id],
        },
    )

    body = ask("tell me about HDFC ELSS").json()
    assert_valid_response(body)
    assert body["kind"] == "not_found"
    # The generator keeps the best in-scope source, which beats a generic AMC link.
    assert body["citation"]["url"] in {page.url for page in CORPUS_PAGES}


@pytest.mark.parametrize("message", ["", "x" * 1001])
def test_message_length_is_enforced(message: str) -> None:
    assert ask(message).status_code == 422
