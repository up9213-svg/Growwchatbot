"""Health endpoint: reports corpus/index readiness without leaking secrets."""

from __future__ import annotations

import json

from fastapi import APIRouter

from app.config import PROJECT_ROOT, get_settings
from app.schemas import HealthResponse

router = APIRouter()


def _read_manifest() -> dict:
    manifest = PROJECT_ROOT / "data" / "processed" / "index_manifest.json"
    if not manifest.exists():
        return {}
    try:
        return json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _latest_fetch_date() -> str | None:
    pages = PROJECT_ROOT / "data" / "processed" / "pages.jsonl"
    if not pages.exists():
        return None
    latest: str | None = None
    try:
        for line in pages.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            fetched_at = record.get("fetched_at")
            if fetched_at and (latest is None or fetched_at > latest):
                latest = fetched_at
    except (OSError, json.JSONDecodeError):
        return None
    return latest


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    manifest = _read_manifest()

    return HealthResponse(
        status="ok",
        collection=settings.chroma_collection,
        chunk_count=int(manifest.get("chunk_count", 0)),
        last_ingested=manifest.get("built_at") or _latest_fetch_date(),
        model=settings.groq_model,
        embedding_model=settings.embedding_model,
    )
