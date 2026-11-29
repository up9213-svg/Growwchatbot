#!/usr/bin/env python
"""Phase 4 — inspect retrieval decisions for a single question.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\query.py "What is the exit load on HDFC Mid Cap Fund?"
    .\\.venv\\Scripts\\python.exe scripts\\query.py "ELSS lock-in"
    .\\.venv\\Scripts\\python.exe scripts\\query.py "expense ratio of HDFC Small Cap Fund"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.rag.context import format_context  # noqa: E402
from app.rag.retriever import Retriever  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Debug the retriever.")
    parser.add_argument("question", help="Question to retrieve for.")
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--context", action="store_true", help="Print LLM-ready context blocks.")
    args = parser.parse_args()

    retriever = Retriever()
    result = retriever.retrieve(args.question, top_k=args.top_k)

    print(f"Question:          {args.question}")
    print(f"Detected scheme:   {result.scheme_id or 'none'}")
    print(f"Detected fact:     {result.fact_type or 'none'}")
    print(f"Ambiguous:         {result.ambiguous}")
    print(f"Needs clarify:     {result.needs_clarification}")
    print(f"Top score:         {result.top_score:.3f}")
    print(f"Below threshold:   {result.below_threshold}")
    print(f"Not-found reason:  {result.not_found_reason or 'none'}")

    if not result.hits:
        print("\nNo chunks retrieved.")
        return 0

    print(f"\n{'#':<3} {'SCORE':>6} {'COS':>6} {'LEX':>6}  SCHEME | TYPE | CHUNK")
    print("-" * 100)
    for rank, hit in enumerate(result.hits, start=1):
        print(
            f"{rank:<3} {hit.score:>6.3f} {hit.cosine_similarity:>6.3f} "
            f"{hit.lexical_overlap:>6.3f}  {hit.scheme_id} | {hit.fact_type} | {hit.chunk_id}"
        )
        print(f"     {hit.text[:150]}")
        print(f"     source: {hit.source_url}")

    if args.context:
        print("\n--- Context blocks ---")
        print(format_context(result))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
