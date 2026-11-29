#!/usr/bin/env python
"""Dev helper: print cleaned text lines around a marker in a saved snapshot."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: inspect_text.py <html-path> [start-marker] [end-marker] [limit]")
        return 2

    path = Path(sys.argv[1])
    start = sys.argv[2] if len(sys.argv) > 2 else ""
    end = sys.argv[3] if len(sys.argv) > 3 else ""
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 180

    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "svg", "img", "iframe"]):
        tag.decompose()

    lines = [re.sub(r"\s+", " ", line).strip() for line in soup.get_text("\n", strip=True).splitlines()]
    lines = [line for line in lines if line]

    start_index = 0
    if start:
        start_index = next(
            (index for index, line in enumerate(lines) if start.lower() in line.lower()),
            0,
        )

    for index in range(start_index, min(len(lines), start_index + limit)):
        print(f"{index:04d}: {lines[index]}")
        if end and index > start_index and end.lower() in lines[index].lower():
            break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
