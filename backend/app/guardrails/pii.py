"""PII detection. Returns a category only; never returns or logs the matched text."""

from __future__ import annotations

import re
from dataclasses import dataclass

PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
PHONE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
OTP = re.compile(
    r"(?:\b(?:otp|one[ -]?time password)\b.{0,25}?\b\d{4,8}\b)"
    r"|(?:\b\d{4,8}\b.{0,25}?\b(?:otp|one[ -]?time password)\b)",
    re.IGNORECASE,
)
ACCOUNT = re.compile(
    r"(?:\b(?:a\s*/?\s*c|account|acct)\b.{0,25}?\b\d{9,18}\b)"
    r"|(?:\b\d{9,18}\b.{0,25}?\b(?:a\s*/?\s*c|account|acct)\b)",
    re.IGNORECASE,
)

PATTERNS = (
    ("pan", PAN),
    ("aadhaar", AADHAAR),
    ("email", EMAIL),
    ("phone", PHONE),
    ("otp", OTP),
    ("account_number", ACCOUNT),
)


@dataclass(frozen=True)
class PiiResult:
    detected: bool
    category: str | None = None


def detect_pii(text: str) -> PiiResult:
    for category, pattern in PATTERNS:
        if pattern.search(text):
            return PiiResult(detected=True, category=category)
    return PiiResult(detected=False)
