"""RAG Stage 3 — bundled vector index and manifest bookkeeping.

The index is 46 precomputed MiniLM vectors in ``data/processed/vectors.npz``.
Queries are embedded with the bundled ONNX model and scored in memory with
cosine similarity. This keeps the local demo and the Vercel function on the
exact same code path, with no ChromaDB or writable filesystem at request time.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from app.config import PROJECT_ROOT, get_settings
from app.rag.embedder import EXPECTED_DIMENSION, Embedder

MANIFEST_PATH = PROJECT_ROOT / "data" / "processed" / "index_manifest.json"
VECTORS_PATH = PROJECT_ROOT / "data" / "processed" / "vectors.npz"
CHUNKS_PATH = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"

METADATA_FIELDS = (
    "page_id",
    "scheme_id",
    "scheme_name",
    "amc",
    "section",
    "fact_type",
    "chunk_type",
    "source_url",
    "page_title",
    "fetched_at",
    "content_hash",
    "value",
    "token_count",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def corpus_hash(chunks: Iterable[dict]) -> str:
    """Stable hash of chunk content; independent of JSONL row order."""

    payload = "".join(
        f"{row['chunk_id']}|{row.get('content_hash', '')}\n"
        for row in sorted(chunks, key=lambda item: item["chunk_id"])
    )
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def flatten_metadata(chunk: dict) -> dict[str, Any]:
    """Keep only primitive values, including the atomic answer when present."""

    metadata: dict[str, Any] = {}
    for field in METADATA_FIELDS:
        value = chunk.get(field)
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            metadata[field] = value
    return metadata


def read_manifest(path: Path | None = None) -> dict[str, Any]:
    path = path or MANIFEST_PATH
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def load_chunks(path: Path | None = None) -> list[dict]:
    path = path or CHUNKS_PATH
    if not path.is_file():
        return []
    chunks: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            chunks.append(json.loads(line))
    return chunks


def load_vectors(path: Path | None = None) -> tuple[np.ndarray, np.ndarray]:
    path = path or VECTORS_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Missing vector index: {path}. Run scripts/build_index.py.")
    with np.load(path, allow_pickle=False) as data:
        return data["ids"], data["embeddings"]


class Indexer:
    """Immutable in-memory cosine index built from a committed NPZ file."""

    def __init__(
        self,
        embedder: Embedder | None = None,
        *,
        vectors_path: Path | None = None,
        chunks_path: Path | None = None,
        manifest_path: Path | None = None,
    ) -> None:
        settings = get_settings()
        self.embedder = embedder or Embedder(settings.embedding_model)
        self.vectors_path = Path(vectors_path or VECTORS_PATH)
        self.chunks_path = Path(chunks_path or CHUNKS_PATH)
        self.manifest_path = Path(manifest_path or MANIFEST_PATH)
        self._records: list[tuple[str, np.ndarray, dict]] | None = None

    @property
    def records(self) -> list[tuple[str, np.ndarray, dict]]:
        if self._records is None:
            ids, embeddings = load_vectors(self.vectors_path)
            chunks = {chunk["chunk_id"]: chunk for chunk in load_chunks(self.chunks_path)}
            if len(ids) != len(embeddings) or not len(ids):
                raise ValueError("Vector index is empty or misaligned with its chunks.")
            missing = set(ids) - set(chunks)
            if missing:
                raise ValueError(f"Vector index references unknown chunks: {sorted(missing)[:3]}")
            self._records = [
                (str(chunk_id), np.asarray(vector, dtype=np.float32), chunks[str(chunk_id)])
                for chunk_id, vector in zip(ids, embeddings)
            ]
        return self._records

    def count(self) -> int:
        return len(self.records)

    def write_vectors(self, chunks: list[dict], *, batch_size: int = 32) -> int:
        """Embed chunks and atomically replace the committed NPZ index."""

        if not chunks:
            raise ValueError("No chunks to index.")
        vectors = self.embedder.encode(
            [chunk["text"] for chunk in chunks], batch_size=batch_size
        )
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.shape != (len(chunks), EXPECTED_DIMENSION):
            raise ValueError(f"Unexpected embedding matrix shape: {matrix.shape}")

        self.vectors_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.vectors_path.with_name(self.vectors_path.name + ".tmp")
        with temporary.open("wb") as handle:
            np.savez(
                handle,
                ids=np.asarray([chunk["chunk_id"] for chunk in chunks], dtype=str),
                embeddings=matrix,
            )
        temporary.replace(self.vectors_path)
        self._records = None
        return len(chunks)

    def upsert(
        self,
        chunks: list[dict],
        *,
        batch_size: int = 32,
        show_progress_bar: bool = False,
    ) -> int:
        """Build-time alias retained for the existing build script."""

        del show_progress_bar
        return self.write_vectors(chunks, batch_size=batch_size)

    def query(
        self,
        text: str,
        top_k: int = 6,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        vector = np.asarray(self.embedder.encode_one(text), dtype=np.float32)
        matches: list[dict[str, Any]] = []

        for chunk_id, document_vector, chunk in self.records:
            if where:
                if not all(
                    chunk.get(field) == condition.get("$eq")
                    for field, condition in where.items()
                ):
                    continue
            similarity = float(np.dot(vector, document_vector))
            matches.append(
                {
                    "id": chunk_id,
                    "document": chunk["text"],
                    "metadata": flatten_metadata(chunk),
                    # Retriever converts distance back to cosine similarity.
                    "distance": 1.0 - similarity,
                }
            )

        matches.sort(key=lambda item: item["distance"])
        return matches[: max(top_k, 0)]

    def write_manifest(self, chunks: list[dict]) -> Path:
        payload = {
            "collection": get_settings().index_name,
            "embedding_model": self.embedder.model_name,
            "embedding_runtime": "onnx",
            "dimension": self.embedder.dimension,
            "chunk_count": len(chunks),
            "corpus_hash": corpus_hash(chunks),
            "built_at": utc_now_iso(),
            "source_pages": len({chunk.get("page_id") for chunk in chunks}),
        }
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.manifest_path.with_name(self.manifest_path.name + ".tmp")
        temp.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        temp.replace(self.manifest_path)
        return self.manifest_path

    def is_stale(self, chunks: list[dict]) -> bool:
        manifest = read_manifest(self.manifest_path)
        if (
            not manifest
            or manifest.get("corpus_hash") != corpus_hash(chunks)
            or manifest.get("embedding_model") != self.embedder.model_name
            or int(manifest.get("chunk_count", -1)) != len(chunks)
            or not self.vectors_path.is_file()
        ):
            return True
        try:
            ids, embeddings = load_vectors(self.vectors_path)
        except (OSError, ValueError, KeyError):
            return True
        expected = {chunk["chunk_id"] for chunk in chunks}
        return (
            len(ids) != len(chunks)
            or embeddings.shape != (len(chunks), EXPECTED_DIMENSION)
            or set(map(str, ids)) != expected
        )
