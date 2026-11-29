#!/usr/bin/env python
"""Phase 1 — snapshot the five allowlisted corpus pages.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\fetch_corpus.py
    .\\.venv\\Scripts\\python.exe scripts\\fetch_corpus.py --force
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.config import CORPUS_PAGES  # noqa: E402
from app.rag.loader import fetch_all, write_pages_jsonl  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Snapshot the five corpus pages.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Refetch even when a valid cached snapshot exists.",
    )
    args = parser.parse_args()

    records, errors = fetch_all(CORPUS_PAGES, force=args.force)
    output = write_pages_jsonl(records)

    print(f"{'PAGE':<16} {'STATUS':<8} {'HTTP':<5} {'BYTES':>9}  TITLE")
    print("-" * 100)
    for record in records:
        print(
            f"{record.page_id:<16} {'ok':<8} {record.http_status:<5} "
            f"{record.byte_size:>9}  {record.title[:55]}"
        )
    for page, message in errors:
        print(f"{page.page_id:<16} {'FAILED':<8} {'-':<5} {'-':>9}  {message[:55]}")

    print(f"\nWrote {len(records)} record(s) to {output}")
    if errors:
        print(f"{len(errors)} page(s) failed. Fix the errors and re-run.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
