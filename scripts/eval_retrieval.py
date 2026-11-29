#!/usr/bin/env python
"""Phase 4 — measure retrieval hit@3 on the golden question subset.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\eval_retrieval.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.rag.retriever import Retriever  # noqa: E402

GOLDEN = PROJECT_ROOT / "eval" / "golden_qa.jsonl"


def main() -> int:
    rows = [
        json.loads(line)
        for line in GOLDEN.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    retriever = Retriever()
    hits_at_3 = 0

    for row in rows:
        result = retriever.retrieve(row["question"])
        # Phase 7 renamed these keys; accept the Phase 4 names as well.
        expected_scheme = row.get("scheme", row.get("scheme_id"))
        expected_text = row.get("value_contains", row.get("expected_text", "")).lower()
        found = any(
            hit.scheme_id == expected_scheme and expected_text in hit.text.lower()
            for hit in result.hits[:3]
        )
        hits_at_3 += int(found)
        status = "PASS" if found else "FAIL"
        print(
            f"{status} | {row['question'][:52]:<52} | top={result.hits[0].fact_type if result.hits else '-':<12} "
            f"| scheme={result.scheme_id or '-':<14} | score={result.top_score:.3f}"
        )
        if not found:
            for hit in result.hits[:3]:
                print(f"        got: {hit.scheme_id} | {hit.text[:110]}")

    rate = hits_at_3 / len(rows) if rows else 0.0
    print(f"\nhit@3: {hits_at_3}/{len(rows)} = {rate:.1%}")
    return 0 if rate >= 0.85 else 1


if __name__ == "__main__":
    raise SystemExit(main())
