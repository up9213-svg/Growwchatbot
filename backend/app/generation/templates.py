"""Approved copy deck — one outbound link per response."""

from __future__ import annotations

from app.config import get_settings
from app.utils.sources import AMC_URL

SCHEMES = "HDFC Large Cap, HDFC Flexi Cap, HDFC ELSS Tax Saver, or HDFC Mid Cap"


def refusal() -> str:
    url = get_settings().educational_url
    return (
        "I can only share factual information about the schemes covered here and can’t offer "
        f"buy/sell, portfolio, or suitability advice. For investor education, see SEBI’s official resources: {url}."
    )


def pii() -> str:
    return (
        "I can’t accept or store personal details such as PAN, Aadhaar, account numbers, OTPs, "
        f"emails, or phone numbers. Please ask a general question about the schemes covered here: {AMC_URL}."
    )


def performance() -> str:
    url = get_settings().factsheet_url
    return (
        "I can’t calculate or compare returns. For official performance data, "
        f"see the HDFC AMC factsheet: {url}."
    )


def not_found(best_url: str | None = None) -> str:
    url = best_url or AMC_URL
    return (
        "I couldn’t find that in the official pages covered by this assistant. "
        f"You can check the scheme page directly: {url}."
    )


def clarify() -> str:
    return (
        f"Which scheme do you mean — {SCHEMES}? "
        f"You can also see all schemes on the AMC page: {AMC_URL}."
    )
