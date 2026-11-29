"""Source-tagged context blocks for the generation layer.

Every block carries exactly one allowlisted Groww URL and the source's fetch
date, so the final answer can cite one source without inventing a link.
"""

from __future__ import annotations

from app.config import is_allowed_url
from app.rag.retriever import RetrievalResult

MAX_CONTEXT_CHUNKS = 6


def _source_date(fetched_at: str) -> str:
    return fetched_at[:10] if fetched_at else "unknown"


def format_context(result: RetrievalResult, max_chunks: int = MAX_CONTEXT_CHUNKS) -> str:
    blocks: list[str] = []
    for index, hit in enumerate(result.hits[:max_chunks], start=1):
        blocks.append(
            f"[S{index}] scheme: {hit.scheme_name} | section: {hit.section} | "
            f"source: {hit.source_url} | updated: {_source_date(hit.fetched_at)}\n"
            f"{hit.text}"
        )
    return "\n\n".join(blocks)


def citation_map(result: RetrievalResult) -> dict[str, dict[str, str]]:
    mapping: dict[str, dict[str, str]] = {}
    for index, hit in enumerate(result.hits[:MAX_CONTEXT_CHUNKS], start=1):
        mapping[f"S{index}"] = {
            "url": hit.source_url,
            "title": hit.page_title,
            "scheme_id": hit.scheme_id,
            "section": hit.section,
            "updated": _source_date(hit.fetched_at),
            "chunk_id": hit.chunk_id,
        }
    return mapping


def first_citation_url(result: RetrievalResult) -> str | None:
    """Best fallback citation: the highest-scoring allowlisted hit."""

    for hit in result.hits:
        if is_allowed_url(hit.source_url):
            return hit.source_url
    return None
