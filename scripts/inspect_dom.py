#!/usr/bin/env python
"""Dev helper: show the DOM chain around labels in a saved snapshot."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

DEFAULT_LABELS = [
    "Expense ratio",
    "Exit load",
    "Minimum SIP",
    "Fund benchmark",
    "Fund size",
    "Lock-in",
    "Risk",
]


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: inspect_dom.py <html-path> [label ...]")
        return 2

    path = Path(sys.argv[1])
    labels = sys.argv[2:] or DEFAULT_LABELS
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")

    for label in labels:
        print("=" * 32, label)
        hits = soup.find_all(string=re.compile(re.escape(label), re.IGNORECASE))
        print("hits:", len(hits))
        for text_node in hits[:4]:
            node = text_node.parent
            chain: list[str] = []
            current = node
            for _ in range(5):
                if current is None:
                    break
                chain.append(f"{current.name}.{current.get('class')}")
                current = current.parent
            print(" | ".join(chain))
            print("   TEXT:", re.sub(r"\s+", " ", node.get_text(" ", strip=True))[:240])

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
