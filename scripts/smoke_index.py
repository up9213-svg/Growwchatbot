#!/usr/bin/env python
"""Phase 3 smoke check: run a few representative queries against Chroma."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.rag.indexer import Indexer  # noqa: E402

QUERIES = (
    "expense ratio HDFC Flexi Cap",
    "ELSS lock-in period",
    "exit load HDFC ELSS Tax Saver",
    "minimum SIP HDFC Large Cap",
    "benchmark HDFC Mid Cap",
    "total AUM HDFC Mutual Fund",
    "how to download capital gains statement",
)


def main() -> int:
    indexer = Indexer()

    for query in QUERIES:
        print("=" * 90)
        print(f"QUERY: {query}")
        hits = indexer.query(query, top_k=3)
        if not hits:
            print("  (no index)")
            continue
        for rank, hit in enumerate(hits, start=1):
            similarity = 1.0 - hit["distance"]
            print(
                f"  {rank}. {similarity:.3f} | {hit['metadata'].get('scheme_id')} "
                f"| {hit['metadata'].get('fact_type')} | {hit['document'][:100]}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
