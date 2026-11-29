#!/usr/bin/env python
"""Phase 5 — end-to-end smoke check of POST /api/chat.

Run from the repo root:
    .\\.venv\\Scripts\\python.exe scripts\\smoke_chat.py

Factual answers take the extractive path, so no GROQ_API_KEY is needed.
If a key is present, synthetic/section questions exercise the live LLM too.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

QUESTIONS = (
    "What is the expense ratio of HDFC Flexi Cap Fund?",
    "What is the exit load on HDFC Mid Cap Fund?",
    "ELSS lock-in period",
    "minimum SIP HDFC ELSS",
    "benchmark HDFC Mid Cap",
    "total AUM HDFC Mutual Fund",
    "risk level HDFC Large Cap",
    # Section-level questions have no atomic value, so these use the live LLM
    # when a key is configured (otherwise they safely fall back to not_found).
    "What is the investment objective of HDFC Flexi Cap Fund?",
    "What is the investment objective of HDFC Mid Cap Fund?",
    "Should I buy HDFC Mid Cap?",
    "My PAN is ABCDE1234F",
    "HDFC Flexi Cap 3 year returns",
    "how to download capital gains statement",
    "expense ratio of HDFC Small Cap Fund",
    "what is the expense ratio?",
)


def main() -> int:
    client = TestClient(app)
    settings = get_settings()
    print(f"Model: {settings.groq_model} | key configured: {bool(settings.groq_api_key)}")

    for question in QUESTIONS:
        response = client.post("/api/chat", json={"message": question})
        if response.status_code != 200:
            print(f"ERROR {response.status_code}: {question}")
            continue
        body = response.json()
        print("=" * 100)
        print(f"Q: {question}")
        print(f"kind={body['kind']} | scheme={body['scheme']} | fact={body['fact_type']} "
              f"| updated={body['last_updated']}")
        print(f"A: {body['answer']}")
        print(f"Source: {body['citation']['title']} — {body['citation']['url']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
