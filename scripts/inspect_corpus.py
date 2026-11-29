#!/usr/bin/env python
"""Inspect saved corpus snapshots: headings + first occurrence of key facts."""

from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from bs4 import BeautifulSoup  # noqa: E402

from app.config import CORPUS_PAGES  # noqa: E402
from app.rag.loader import snapshot_paths  # noqa: E402

KEYWORDS: dict[str, str] = {
    "expense_ratio": r"expense\s*ratio",
    "exit_load": r"exit\s*load",
    "min_sip": r"minimum\s+sip",
    "lock_in": r"lock[\s-]?in",
    "riskometer": r"riskometer",
    "benchmark": r"benchmark",
    "statement": r"capital\s*gain|statement",
    "aum": r"\bAUM\b|fund\s*size",
    "min_investment": r"minimum\s+(investment|lumpsum|one[\s-]?time)",
}


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def main() -> int:
    for page in CORPUS_PAGES:
        html_path, _ = snapshot_paths(page)
        if not html_path.exists():
            print(f"{page.page_id}: MISSING SNAPSHOT")
            continue

        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "lxml")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        text = clean(soup.get_text(" "))
        headings: list[str] = []
        for tag in soup.find_all(["h1", "h2", "h3"]):
            heading = clean(tag.get_text(" "))
            if heading and heading not in headings:
                headings.append(heading)

        print("=" * 100)
        print(f"{page.page_id} | {clean(soup.title.get_text(' ')) if soup.title else ''}")
        print("HEADINGS: " + " | ".join(headings[:30]))

        for label, pattern in KEYWORDS.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                print(f"  [{label}] NOT FOUND")
                continue
            start = max(0, match.start() - 70)
            end = min(len(text), match.end() + 180)
            print(f"  [{label}] ...{text[start:end]}...")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
