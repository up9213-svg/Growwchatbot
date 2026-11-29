from __future__ import annotations

import math

from app.rag.embedder import EXPECTED_DIMENSION, Embedder


def test_embedding_shape_and_normalization() -> None:
    embedder = Embedder()
    vectors = embedder.encode(["Expense ratio: 0.74%", "Lock-in: 3 years"])

    assert len(vectors) == 2
    assert all(len(vector) == EXPECTED_DIMENSION for vector in vectors)
    for vector in vectors:
        norm = math.sqrt(sum(value * value for value in vector))
        assert abs(norm - 1.0) < 1e-3


def test_same_text_produces_same_vector() -> None:
    embedder = Embedder()
    text = "HDFC ELSS Tax Saver Fund Direct Plan Growth — Exit load: Nil"

    assert embedder.encode([text]) == embedder.encode([text])


def test_empty_input_returns_empty_list() -> None:
    assert Embedder().encode([]) == []
