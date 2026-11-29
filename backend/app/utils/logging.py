"""Structured JSON logs for answer decisions.

Rule: log metadata only. Message text, PII values, retrieved document text,
and prompt contents must never appear in a log record.
"""

from __future__ import annotations

import json
import logging

from app.config import get_settings

LOGGER_NAME = "groww_faq"

logger = logging.getLogger(LOGGER_NAME)
logger.setLevel(get_settings().log_level.upper())
logger.propagate = True

if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)


def log_answer(
    *,
    request_id: str,
    kind: str,
    scheme: str | None,
    fact_type: str | None,
    top_score: float,
    latency_ms: float,
    llm_used: bool,
    validation_failures: tuple[str, ...] = (),
    pii_category: str | None = None,
) -> None:
    record = {
        "event": "chat_answer",
        "request_id": request_id,
        "kind": kind,
        "scheme": scheme,
        "fact_type": fact_type,
        "top_score": round(float(top_score), 4),
        "latency_ms": round(float(latency_ms), 2),
        "llm_used": bool(llm_used),
        "validation_failures": list(validation_failures),
        "pii_category": pii_category,
    }
    logger.info(json.dumps(record, ensure_ascii=False))
