#!/usr/bin/env python
"""Dev helper: inspect chunk text.

Usage:
    python scripts/inspect_chunks.py --page hdfc-large-cap --type section
    python scripts/inspect_chunks.py --section "Fund house" --full
    python scripts/inspect_chunks.py --grep returns
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHUNKS = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page")
    parser.add_argument("--type", dest="chunk_type")
    parser.add_argument("--section")
    parser.add_argument("--grep")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()

    rows = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines() if line]

    shown = 0
    for row in rows:
        if args.page and row["page_id"] != args.page:
            continue
        if args.chunk_type and row["chunk_type"] != args.chunk_type:
            continue
        if args.section and args.section.lower() not in row["section"].lower():
            continue
        if args.grep and not re.search(args.grep, row["text"], re.IGNORECASE):
            continue
        shown += 1
        print(f"### {row['page_id']} | {row['chunk_type']} | {row['section']} | {row['token_count']} tok")
        print(row["text"] if args.full else row["text"][:300])
        print()
        if shown >= args.limit:
            break

    print(f"-- {shown} chunk(s) shown")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
