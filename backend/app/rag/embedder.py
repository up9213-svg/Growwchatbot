"""RAG Stage 3 — local embeddings.

`all-MiniLM-L6-v2` runs on CPU and produces normalized 384-dimensional vectors.
The model is loaded lazily and cached so the FastAPI process embeds a query
without re-reading the checkpoint on every request.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from app.config import get_settings

EXPECTED_DIMENSION = 384
DEFAULT_BATCH_SIZE = 64
# Force CPU: the demo laptop has no CUDA GPU and the CPU wheel is much smaller.
DEVICE = "cpu"


@lru_cache(maxsize=2)
def _load_model(model_name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name, device=DEVICE)


class Embedder:
    """Thin, testable wrapper around SentenceTransformer."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self.dimension = EXPECTED_DIMENSION

    @property
    def model(self):
        return _load_model(self.model_name)

    def encode(
        self,
        texts: list[str] | tuple[str, ...],
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
        show_progress_bar: bool = False,
    ) -> list[list[float]]:
        if not texts:
            return []

        vectors = self.model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=show_progress_bar,
            convert_to_numpy=True,
        )

        result: list[list[float]] = []
        for vector in np.asarray(vectors):
            if vector.shape[0] != EXPECTED_DIMENSION:
                raise ValueError(
                    f"Expected {EXPECTED_DIMENSION}-dimensional embeddings, got {vector.shape[0]}"
                )
            result.append([float(value) for value in vector])
        return result

    def encode_one(self, text: str) -> list[float]:
        return self.encode([text])[0]
