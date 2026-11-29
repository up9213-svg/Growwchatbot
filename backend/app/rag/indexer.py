"""RAG Stage 3 — ChromaDB indexing and manifest bookkeeping."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import chromadb
from chromadb.config import Settings

from app.config import PROJECT_ROOT, get_settings
from app.rag.embedder import Embedder

MANIFEST_PATH = PROJECT_ROOT / "data" / "processed" / "index_manifest.json"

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


def flatten_metadata(chunk: dict) -> dict[str, str | int | float | bool]:
    """Chroma only accepts primitives in metadata."""

    metadata: dict[str, str | int | float | bool] = {}
    for field in METADATA_FIELDS:
        value = chunk.get(field)
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            metadata[field] = value
        else:
            metadata[field] = str(value)
    metadata["token_count"] = int(chunk.get("token_count", 0))
    return metadata


def read_manifest(path: Path | None = None) -> dict:
    target = path or MANIFEST_PATH
    if not target.exists():
        return {}
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


class Indexer:
    def __init__(
        self,
        chroma_dir: Path | None = None,
        collection_name: str | None = None,
        embedder: Embedder | None = None,
        manifest_path: Path | None = None,
    ) -> None:
        settings = get_settings()
        self.chroma_dir = Path(chroma_dir or settings.chroma_dir)
        self.collection_name = collection_name or settings.chroma_collection
        self.embedder = embedder or Embedder(settings.embedding_model)
        self.manifest_path = Path(manifest_path or MANIFEST_PATH)
        self._client: chromadb.PersistentClient | None = None

    @property
    def client(self) -> chromadb.PersistentClient:
        if self._client is None:
            self.chroma_dir.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(
                path=str(self.chroma_dir),
                settings=Settings(anonymized_telemetry=False),
            )
        return self._client

    def get_collection(self):
        """Return the collection, or None when the index has not been built."""

        try:
            return self.client.get_collection(self.collection_name)
        except Exception:  # noqa: BLE001 - Chroma raises a private exception type
            return None

    def ensure_collection(self):
        return self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def rebuild(self):
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:  # noqa: BLE001 - collection may not exist yet
            pass
        return self.client.create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert(
        self,
        chunks: list[dict],
        *,
        batch_size: int = 64,
        show_progress_bar: bool = False,
    ) -> int:
        if not chunks:
            return 0

        collection = self.ensure_collection()
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            vectors = self.embedder.encode(
                [chunk["text"] for chunk in batch],
                batch_size=batch_size,
                show_progress_bar=show_progress_bar,
            )
            collection.upsert(
                ids=[chunk["chunk_id"] for chunk in batch],
                documents=[chunk["text"] for chunk in batch],
                metadatas=[flatten_metadata(chunk) for chunk in batch],
                embeddings=vectors,
            )
        return len(chunks)

    def count(self) -> int:
        collection = self.get_collection()
        return collection.count() if collection is not None else 0

    def query(
        self,
        text: str,
        top_k: int = 6,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        collection = self.get_collection()
        if collection is None:
            return []

        vector = self.embedder.encode_one(text)
        result = collection.query(
            query_embeddings=[vector],
            n_results=min(top_k, max(collection.count(), 1)),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        hits: list[dict[str, Any]] = []
        for index, chunk_id in enumerate(result["ids"][0]):
            hits.append(
                {
                    "id": chunk_id,
                    "document": result["documents"][0][index],
                    "metadata": result["metadatas"][0][index],
                    "distance": float(result["distances"][0][index]),
                }
            )
        return hits

    def write_manifest(self, chunks: list[dict]) -> Path:
        payload = {
            "collection": self.collection_name,
            "embedding_model": self.embedder.model_name,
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
        return (
            not manifest
            or manifest.get("corpus_hash") != corpus_hash(chunks)
            or manifest.get("embedding_model") != self.embedder.model_name
            or int(manifest.get("chunk_count", -1)) != len(chunks)
            or self.count() != len(chunks)
        )
