#!/usr/bin/env python
"""Build the committed MiniLM vector index from chunks.jsonl.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\build_index.py
    .\\.venv\\Scripts\\python.exe scripts\\build_index.py --smoke-query "ELSS lock-in"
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
    parser = argparse.ArgumentParser(description="Build the bundled ONNX vector index.")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Embedding batch size (default: 32).",
    )
    parser.add_argument(
        "--smoke-query",
        default="expense ratio HDFC Flexi Cap",
        help="Query to print after indexing (default: expense ratio HDFC Flexi Cap).",
    )
    parser.add_argument("--no-smoke", action="store_true", help="Skip the smoke query.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild even when the committed vectors look current.",
    )
    args = parser.parse_args()

    chunks = load_chunks(CHUNKS_JSONL)
    indexer = Indexer()

    if args.force or indexer.is_stale(chunks):
        print("Embedding chunks with bundled ONNX MiniLM ...")
        written = indexer.write_vectors(chunks, batch_size=args.batch_size)
        manifest = indexer.write_manifest(chunks)
        print(f"Wrote {written} vector(s) to {indexer.vectors_path}")
        print(f"Wrote manifest: {manifest}")
    else:
        print(f"Index is current: {indexer.count()} vector(s) in {indexer.vectors_path}")

    if not args.no_smoke:
        print(f"\nSmoke query: {args.smoke_query!r}")
        for rank, hit in enumerate(indexer.query(args.smoke_query, top_k=3), start=1):
            similarity = 1.0 - hit["distance"]
            print(
                f"  {rank}. similarity={similarity:.3f} | {hit['metadata'].get('scheme_id')} "
                f"| {hit['metadata'].get('fact_type')} | {hit['document'][:110]}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
