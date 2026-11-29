#!/usr/bin/env python
"""Phase 3 — embed the chunks into ChromaDB and write the index manifest.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\build_index.py --rebuild
    .\\.venv\\Scripts\\python.exe scripts\\build_index.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.config import is_allowed_url  # noqa: E402
from app.rag.chunker import CHUNKS_JSONL  # noqa: E402
from app.rag.indexer import Indexer  # noqa: E402

REQUIRED_FIELDS = (
    "chunk_id",
    "page_id",
    "scheme_id",
    "scheme_name",
    "text",
    "source_url",
    "page_title",
    "fetched_at",
    "token_count",
)


def load_chunks(path: Path) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run scripts/build_chunks.py first.")

    chunks: list[dict] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        chunk = json.loads(line)
        missing = [field for field in REQUIRED_FIELDS if field not in chunk]
        if missing:
            raise SystemExit(f"Line {number}: missing fields {missing}")
        if not is_allowed_url(chunk["source_url"]):
            raise SystemExit(f"Line {number}: URL outside the frozen corpus: {chunk['source_url']}")
        chunks.append(chunk)

    if not chunks:
        raise SystemExit(f"{path} contains no chunks.")
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Chroma index from chunks.jsonl.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Delete and recreate the collection instead of upserting.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=64,
        help="Embedding batch size (default: 64).",
    )
    parser.add_argument(
        "--smoke-query",
        default="expense ratio HDFC Flexi Cap",
        help="Query to print after indexing (default: expense ratio HDFC Flexi Cap).",
    )
    parser.add_argument("--no-smoke", action="store_true", help="Skip the smoke query.")
    args = parser.parse_args()

    chunks = load_chunks(CHUNKS_JSONL)
    indexer = Indexer()

    if args.rebuild:
        print("Rebuilding collection...")
        indexer.rebuild()
    elif indexer.is_stale(chunks):
        print("Index is stale or missing; upserting all chunks.")

    written = indexer.upsert(
        chunks, batch_size=args.batch_size, show_progress_bar=True
    )
    actual = indexer.count()
    print(f"\nEmbedded {written} chunk(s); collection contains {actual} vector(s).")

    if actual != len(chunks):
        print("ERROR: collection count does not match chunk count.", file=sys.stderr)
        return 1

    manifest = indexer.write_manifest(chunks)
    print(f"Wrote manifest: {manifest}")

    if not args.no_smoke:
        print(f"\nSmoke query: {args.smoke_query!r}")
        for rank, hit in enumerate(indexer.query(args.smoke_query, top_k=3), start=1):
            score = 1.0 - hit["distance"]
            print(
                f"  {rank}. similarity={score:.3f} | {hit['metadata'].get('scheme_id')} "
                f"| {hit['metadata'].get('fact_type')} | {hit['document'][:110]}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
