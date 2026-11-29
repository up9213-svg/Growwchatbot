"""RAG Stage 3 — local embeddings for the serverless build.

`all-MiniLM-L6-v2` is bundled as ONNX with a Rust tokenizer. This avoids
PyTorch and keeps the Vercel function small enough to deploy. The model is
loaded lazily and cached so the function embeds queries without re-reading the
checkpoint on every request.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from app.config import get_settings

EXPECTED_DIMENSION = 384
DEFAULT_BATCH_SIZE = 32
MAX_SEQUENCE_LENGTH = 256
ASSET_DIR = Path(__file__).resolve().parent / "assets" / "minilm-onnx"
MODEL_PATH = ASSET_DIR / "model.onnx"
TOKENIZER_PATH = ASSET_DIR / "tokenizer.json"


@lru_cache(maxsize=1)
def _load_runtime():
    """Load the bundled tokenizer and ONNX session once per process."""

    import onnxruntime as ort

    if not MODEL_PATH.is_file() or not TOKENIZER_PATH.is_file():
        raise FileNotFoundError(
            "Bundled MiniLM ONNX assets are missing. Expected them under "
            f"{ASSET_DIR}. Run scripts/prepare_onnx.py to refresh them."
        )

    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.enable_truncation(max_length=MAX_SEQUENCE_LENGTH)
    tokenizer.enable_padding(length=MAX_SEQUENCE_LENGTH)

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(MODEL_PATH),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    return tokenizer, session


class Embedder:
    """Thin, testable wrapper around the bundled ONNX MiniLM model."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self.dimension = EXPECTED_DIMENSION

    @property
    def model(self):
        return _load_runtime()[1]

    def encode(
        self,
        texts: list[str] | tuple[str, ...],
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
        show_progress_bar: bool = False,
    ) -> list[list[float]]:
        """Return normalized 384-d vectors, matching SentenceTransformer output."""

        if not texts:
            return []

        tokenizer, session = _load_runtime()
        encoded = tokenizer.encode_batch(list(texts))

        results: list[list[float]] = []
        for start in range(0, len(encoded), batch_size):
            batch = encoded[start : start + batch_size]
            input_ids = np.asarray([item.ids for item in batch], dtype=np.int64)
            attention_mask = np.asarray([item.attention_mask for item in batch], dtype=np.int64)
            token_type_ids = np.asarray([item.type_ids for item in batch], dtype=np.int64)

            hidden = session.run(
                None,
                {
                    "input_ids": input_ids,
                    "attention_mask": attention_mask,
                    "token_type_ids": token_type_ids,
                },
            )[0]

            mask = attention_mask[:, :, None].astype(np.float32)
            pooled = (hidden * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            normalized = pooled / np.maximum(norms, 1e-9)

            for vector in normalized:
                if vector.shape[0] != EXPECTED_DIMENSION:
                    raise ValueError(
                        f"Expected {EXPECTED_DIMENSION}-dimensional embeddings, got {vector.shape[0]}"
                    )
                results.append([float(value) for value in vector])

        return results

    def encode_one(self, text: str) -> list[float]:
        return self.encode([text])[0]
