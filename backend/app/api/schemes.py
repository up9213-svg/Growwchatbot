"""Read-only scheme metadata for the UI (chips, labels, future filters)."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import CORPUS_PAGES, SCHEME_ALIASES
from app.schemas import SchemeInfo

router = APIRouter()


@router.get("/schemes", response_model=list[SchemeInfo])
def list_schemes() -> list[SchemeInfo]:
    schemes: list[SchemeInfo] = []
    for page in CORPUS_PAGES:
        if page.page_type != "scheme":
            continue
        schemes.append(
            SchemeInfo(
                id=page.scheme_id,
                name=page.scheme_name,
                category=page.category,
                aliases=list(SCHEME_ALIASES.get(page.scheme_id, ())),
                url=page.url,
            )
        )
    return schemes
