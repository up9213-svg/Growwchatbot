"""Intent rules: advice and performance must be caught before retrieval."""

from __future__ import annotations

import re

# A factual question about exit load / lock-in may contain "sell" or "redeem"
# with a time condition; that is not a recommendation.
FACTUAL_CONDITION = re.compile(
    r"\b(?:if|within|after|before)\b[\s\S]{0,60}?"
    r"\b(?:sell|redeem|withdraw|exit)\b"
    r"|\b(?:sell|redeem|withdraw|exit)\b[\s\S]{0,60}?\b(?:if|within|after|before)\b",
    re.IGNORECASE,
)

FACTUAL_SUBJECT = re.compile(
    r"\b(?:exit load|lock[ -]?in|minimum sip|minimum lumpsum|expense ratio|"
    r"benchmark|risk level|riskometer|category|fund size|aum)\b",
    re.IGNORECASE,
)

ADVICE_PATTERNS = (
    r"\bshould i\b",
    r"\bshall i\b",
    r"\bcan i invest\b",
    r"\bis it (?:good|wise|right) to\b",
    r"\bwould you recommend\b",
    r"\brecommend(?:ation|ed)?\b",
    r"\bsuggest\b",
    r"\bwhich (?:fund|scheme) (?:should|is)\b",
    r"\bbest (?:fund|scheme|option)\b",
    r"\bbetter (?:fund|scheme|option)\b",
    r"\bworth it\b",
    # A scheme objective may legitimately mention "a portfolio". Only a
    # possessive form signals advice about the reader's own holdings.
    r"\b(?:your|my|our)\s+portfolio\b",
    r"\ballocate\b|\ballocation\b",
    r"\bsuitable\b|\bsuitability\b",
    r"\bgood\b.{0,40}\bfor me\b",
    r"\bbuy\b|\bsell\b|\bhold\b|\binvest in\b",
)

PERFORMANCE_PATTERNS = (
    r"\breturns?\b",
    r"\bcagr\b|\bxirr\b",
    r"\bprofit\b",
    r"\bperformance\b",
    r"\bhow much would\b",
    r"\bcompare\b|\bbeat\b",
    r"\balpha\b|\bbeta\b|\bsharpe\b",
    r"\bhistorical\b",
)

COMPILED_ADVICE = tuple(re.compile(pattern, re.IGNORECASE) for pattern in ADVICE_PATTERNS)
COMPILED_PERFORMANCE = tuple(
    re.compile(pattern, re.IGNORECASE) for pattern in PERFORMANCE_PATTERNS
)


def detect_advice(text: str) -> bool:
    if FACTUAL_CONDITION.search(text) and FACTUAL_SUBJECT.search(text):
        return False
    return any(pattern.search(text) for pattern in COMPILED_ADVICE)


def detect_performance(text: str) -> bool:
    return any(pattern.search(text) for pattern in COMPILED_PERFORMANCE)
