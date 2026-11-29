#!/usr/bin/env python
"""Phase 2 — chunk the five snapshotted pages into `data/processed/chunks.jsonl`.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\build_chunks.py
    .\\.venv\\Scripts\\python.exe scripts\\build_chunks.py --show 3
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.config import CORPUS_PAGES, CorpusPage  # noqa: E402
from app.rag.chunker import build_chunks, write_chunks_jsonl  # noqa: E402
from app.rag.loader import PAGES_JSONL, snapshot_paths  # noqa: E402
from app.rag.parser import parse_page  # noqa: E402


def load_page_records() -> dict[str, dict]:
    if not PAGES_JSONL.exists():
        raise SystemExit(
            f"Missing {PAGES_JSONL}. Run scripts/fetch_corpus.py first."
        )
    records: dict[str, dict] = {}
    for line in PAGES_JSONL.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            records[record["page_id"]] = record
    return records


def chunk_page(page: CorpusPage, record: dict) -> list:
    html_path, _ = snapshot_paths(page)
    if not html_path.exists():
        raise SystemExit(f"Missing snapshot {html_path}. Run scripts/fetch_corpus.py.")

    parsed = parse_page(html_path.read_text(encoding="utf-8", errors="replace"))
    return build_chunks(
        page,
        parsed,
        fetched_at=record["fetched_at"],
        page_title=record["title"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Chunk the frozen corpus.")
    parser.add_argument(
        "--show",
        type=int,
        default=0,
        help="Print the first N chunks per page for inspection.",
    )
    args = parser.parse_args()

    records = load_page_records()
    all_chunks: list = []

    print(f"{'PAGE':<16} {'FACTS':>6} {'SECT':>5} {'TABLE':>6} {'TOTAL':>6} {'MAXTOK':>7}")
    print("-" * 60)
    for page in CORPUS_PAGES:
        record = records.get(page.page_id)
        if record is None:
            raise SystemExit(f"No page record for {page.page_id}; re-run the loader.")

        chunks = chunk_page(page, record)
        all_chunks.extend(chunks)
        counts = Counter(chunk.chunk_type for chunk in chunks)
        max_tokens = max((chunk.token_count for chunk in chunks), default=0)
        print(
            f"{page.page_id:<16} {counts['fact']:>6} {counts['section']:>5} "
            f"{counts['table_row']:>6} {len(chunks):>6} {max_tokens:>7}"
        )

        if args.show:
            print()
            for chunk in chunks[: args.show]:
                print(f"  [{chunk.chunk_type}] {chunk.text[:150]}")

    output = write_chunks_jsonl(all_chunks)
    over_limit = [chunk for chunk in all_chunks if chunk.token_count > 220]
    print(f"\nWrote {len(all_chunks)} chunk(s) to {output}")
    print(f"Chunks over 220 tokens: {len(over_limit)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
