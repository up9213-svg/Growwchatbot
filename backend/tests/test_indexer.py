from __future__ import annotations

import hashlib
import math
from pathlib import Path

from app.rag.embedder import EXPECTED_DIMENSION
from app.rag.indexer import Indexer, corpus_hash, flatten_metadata, read_manifest


class FakeEmbedder:
    """Deterministic, dependency-free stand-in for SentenceTransformer."""

    model_name = "fake-model"
    dimension = EXPECTED_DIMENSION

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = [(byte - 127.5) / 127.5 for byte in digest[:EXPECTED_DIMENSION]]
        values.extend(0.0 for _ in range(EXPECTED_DIMENSION - len(values)))
        norm = math.sqrt(sum(value * value for value in values)) or 1.0
        return [value / norm for value in values]

    def encode(self, texts, *, batch_size=64, show_progress_bar=False):
        return [self._vector(text) for text in texts]

    def encode_one(self, text: str) -> list[float]:
        return self._vector(text)


def sample_chunks() -> list[dict]:
    return [
        {
            "chunk_id": "hdfc-elss::exit_load::001",
            "page_id": "hdfc-elss",
            "scheme_id": "hdfc-elss",
            "scheme_name": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
            "amc": "HDFC Mutual Fund",
            "section": "Exit load",
            "fact_type": "exit_load",
            "chunk_type": "fact",
            "text": "HDFC ELSS Tax Saver Fund Direct Plan Growth — Exit load: Nil",
            "value": "Nil",
            "source_url": "https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth",
            "page_title": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
            "fetched_at": "2026-11-29T06:01:50Z",
            "token_count": 17,
            "content_hash": "sha256:aaa",
        },
        {
            "chunk_id": "hdfc-elss::lock_in::002",
            "page_id": "hdfc-elss",
            "scheme_id": "hdfc-elss",
            "scheme_name": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
            "amc": "HDFC Mutual Fund",
            "section": "Lock-in",
            "fact_type": "lock_in",
            "chunk_type": "fact",
            "text": "HDFC ELSS Tax Saver Fund Direct Plan Growth — Lock-in: 3 years",
            "value": "3 years",
            "source_url": "https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth",
            "page_title": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
            "fetched_at": "2026-11-29T06:01:50Z",
            "token_count": 19,
            "content_hash": "sha256:bbb",
        },
    ]


def make_indexer(tmp_path: Path) -> Indexer:
    return Indexer(
        chroma_dir=tmp_path / "chroma",
        collection_name="test_collection",
        embedder=FakeEmbedder(),
        manifest_path=tmp_path / "manifest.json",
    )


def test_flatten_metadata_uses_primitives_only() -> None:
    metadata = flatten_metadata(sample_chunks()[0])

    assert metadata["fact_type"] == "exit_load"
    assert metadata["value"] == "Nil"
    assert metadata["token_count"] == 17
    assert all(isinstance(value, (str, int, float, bool)) for value in metadata.values())


def test_upsert_is_idempotent_and_metadata_roundtrips(tmp_path: Path) -> None:
    indexer = make_indexer(tmp_path)
    chunks = sample_chunks()

    assert indexer.upsert(chunks) == 2
    assert indexer.upsert(chunks) == 2
    assert indexer.count() == 2

    stored = indexer.get_collection().get(
        ids=["hdfc-elss::exit_load::001"],
        include=["documents", "metadatas"],
    )
    assert stored["documents"][0] == chunks[0]["text"]
    assert stored["metadatas"][0]["source_url"] == chunks[0]["source_url"]


def test_rebuild_clears_collection(tmp_path: Path) -> None:
    indexer = make_indexer(tmp_path)
    indexer.upsert(sample_chunks())
    assert indexer.count() == 2

    indexer.rebuild()
    assert indexer.count() == 0


def test_manifest_roundtrip_and_staleness(tmp_path: Path) -> None:
    indexer = make_indexer(tmp_path)
    chunks = sample_chunks()
    indexer.upsert(chunks)

    path = indexer.write_manifest(chunks)
    manifest = read_manifest(path)

    assert path.exists()
    assert manifest["chunk_count"] == 2
    assert manifest["embedding_model"] == "fake-model"
    assert manifest["dimension"] == EXPECTED_DIMENSION
    assert manifest["corpus_hash"] == corpus_hash(chunks)
    assert not indexer.is_stale(chunks)

    changed = [dict(chunk) for chunk in chunks]
    changed[0]["content_hash"] = "sha256:changed"
    assert indexer.is_stale(changed)


def test_query_returns_relevant_chunk(tmp_path: Path) -> None:
    indexer = make_indexer(tmp_path)
    indexer.upsert(sample_chunks())

    hits = indexer.query("HDFC ELSS Lock-in: 3 years", top_k=2)

    assert len(hits) == 2
    assert all(hit["metadata"]["scheme_id"] == "hdfc-elss" for hit in hits)
    assert all(-0.001 <= hit["distance"] <= 2.001 for hit in hits)


def test_corpus_hash_is_order_independent() -> None:
    chunks = sample_chunks()
    assert corpus_hash(chunks) == corpus_hash(list(reversed(chunks)))
