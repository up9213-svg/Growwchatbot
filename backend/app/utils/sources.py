"""Source-date and canonical-link helpers (no raw message text is logged)."""

from __future__ import annotations

import json

from app.config import CORPUS_PAGES, PROJECT_ROOT

AMC_URL = CORPUS_PAGES[0].url
PAGES_JSONL = PROJECT_ROOT / "data" / "processed" / "pages.jsonl"
MANIFEST = PROJECT_ROOT / "data" / "processed" / "index_manifest.json"


def latest_source_date() -> str:
    dates: list[str] = []
    for path in (PAGES_JSONL,):
        if not path.exists():
            continue
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    fetched_at = json.loads(line).get("fetched_at", "")
                    if fetched_at:
                        dates.append(fetched_at[:10])
        except (OSError, json.JSONDecodeError):
            pass

    if not dates and MANIFEST.exists():
        try:
            built_at = json.loads(MANIFEST.read_text(encoding="utf-8")).get("built_at", "")
            if built_at:
                dates.append(built_at[:10])
        except (OSError, json.JSONDecodeError):
            pass

    return max(dates) if dates else "unknown"
