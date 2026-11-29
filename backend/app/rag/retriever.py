"""RAG Stage 4 — query understanding, filtering, and reranking."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.config import SCHEME_ALIASES, get_settings
from app.rag.indexer import Indexer

AMC_ALIASES = ("hdfc mutual fund", "hdfc amc", "amc", "all schemes", "fund house")

SCHEME_SPECIFIC_FACTS = frozenset(
    {
        "expense_ratio",
        "exit_load",
        "min_sip",
        "min_lumpsum",
        "lock_in",
        "riskometer",
        "benchmark",
        "scheme_basics",
    }
)

# Ordered: the first matching rule wins.
FACT_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("lock_in", ("lock in", "lockin", "lock-in", "locking period")),
    ("exit_load", ("exit load", "redemption charge", "redemption fee", "exit fee")),
    ("expense_ratio", ("expense ratio", "expense", "management fee")),
    ("min_sip", ("minimum sip", "min sip", "sip minimum", "lowest sip")),
    (
        "min_lumpsum",
        (
            "minimum lumpsum",
            "min lumpsum",
            "minimum lump sum",
            "minimum investment",
            "min investment",
            "minimum one time",
            "lump sum minimum",
        ),
    ),
    ("benchmark", ("benchmark", "tracks index", "index tracked")),
    ("riskometer", ("riskometer", "risk level", "risk rating", "how risky", "risk")),
    (
        "statement_download",
        (
            "capital gain statement",
            "capital gains statement",
            "download statement",
            "statement",
        ),
    ),
    (
        "scheme_basics",
        (
            "fund size",
            "aum",
            "assets under management",
            "category",
            "which category",
            "type of fund",
        ),
    ),
    (
        "general",
        (
            "incorporation date",
            "incorporation",
            "sponsor",
            "trustee",
            "compliance officer",
            "investor service officer",
            "chief executive",
            "md",
            "ceo",
        ),
    ),
)

OUT_OF_SCOPE_PATTERNS = (
    r"\bsmall\s*cap\b",
    r"\bsmallcap\b",
    r"\bbalanced advantage\b",
    r"\bgilt fund\b",
    r"\bindex fund\b",
    r"\bliquid fund\b",
    r"\bsector fund\b",
    r"\bflexi cap fund direct growth plan\b",
)

PERFORMANCE_PATTERNS = (
    r"\bperformance\b",
    r"\bhistorical return",
    r"\bpast return",
    r"\b(?:1|3|5)\s*(?:y|yr|year|years)\s*returns?\b",
    r"\bbest fund",
    r"\btop fund",
    r"\branking\b",
)

STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "about",
        "by",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "me",
        "much",
        "many",
        "my",
        "of",
        "on",
        "please",
        "tell",
        "the",
        "there",
        "to",
        "what",
        "whats",
        "with",
    }
)

TOKEN_PATTERN = re.compile(r"[a-z0-9₹]+")


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    scheme_id: str
    scheme_name: str
    section: str
    fact_type: str
    chunk_type: str
    text: str
    value: str | None
    source_url: str
    page_title: str
    fetched_at: str
    cosine_similarity: float
    lexical_overlap: float
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    hits: tuple[RetrievalHit, ...]
    top_score: float
    below_threshold: bool
    scheme_id: str | None
    fact_type: str | None
    ambiguous: bool
    needs_clarification: bool
    not_found_reason: str | None

    @property
    def is_empty(self) -> bool:
        return not self.hits


def normalize_query(text: str) -> str:
    collapsed_apostrophes = text.lower().replace("'", "")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s₹]", " ", collapsed_apostrophes)).strip()


def _alias_present(normalized: str, alias: str) -> bool:
    target = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", alias.lower().replace("-", " ")))
    return bool(re.search(rf"\b{re.escape(target)}\b", normalized))


def detect_scheme(text: str) -> str | None | str:
    """Resolve a scheme id, the literal "ambiguous", or None."""

    normalized = normalize_query(text)
    matches: list[str] = []
    for scheme_id, aliases in SCHEME_ALIASES.items():
        if any(_alias_present(normalized, alias) for alias in aliases):
            matches.append(scheme_id)

    if len(matches) > 1:
        return "ambiguous"
    if matches:
        return matches[0]
    if any(_alias_present(normalized, alias) for alias in AMC_ALIASES):
        return "amc-hdfc"
    return None


def detect_fact_type(text: str) -> str | None:
    normalized = normalize_query(text)
    for fact_type, keywords in FACT_KEYWORDS:
        if any(keyword in normalized for keyword in keywords):
            return fact_type
    return None


def _tokens(text: str) -> set[str]:
    return {token for token in TOKEN_PATTERN.findall(text.lower()) if token not in STOPWORDS}


def lexical_overlap(query: str, document: str) -> float:
    query_tokens = _tokens(query)
    document_tokens = _tokens(document)
    if not query_tokens or not document_tokens:
        return 0.0
    shared = query_tokens & document_tokens
    return min(1.0, len(shared) / max(1, min(len(query_tokens), len(document_tokens))))


class Retriever:
    def __init__(self, indexer: Indexer | None = None) -> None:
        settings = get_settings()
        self.indexer = indexer or Indexer()
        self.top_k = settings.top_k
        self.score_threshold = settings.score_threshold

    def _empty_result(
        self,
        *,
        scheme_id: str | None,
        fact_type: str | None,
        ambiguous: bool = False,
        needs_clarification: bool = False,
        reason: str | None = None,
    ) -> RetrievalResult:
        return RetrievalResult(
            hits=(),
            top_score=0.0,
            below_threshold=True,
            scheme_id=scheme_id,
            fact_type=fact_type,
            ambiguous=ambiguous,
            needs_clarification=needs_clarification,
            not_found_reason=reason,
        )

    def retrieve(
        self,
        query: str,
        *,
        scheme_id: str | None = None,
        fact_type: str | None = None,
        top_k: int | None = None,
    ) -> RetrievalResult:
        normalized = normalize_query(query)
        detected_scheme = scheme_id or detect_scheme(normalized)
        detected_fact = fact_type or detect_fact_type(normalized)
        ambiguous = detected_scheme == "ambiguous"

        if ambiguous:
            return self._empty_result(
                scheme_id=None,
                fact_type=detected_fact,
                ambiguous=True,
                needs_clarification=True,
                reason="ambiguous",
            )

        if any(re.search(pattern, normalized) for pattern in OUT_OF_SCOPE_PATTERNS):
            return self._empty_result(
                scheme_id=detected_scheme,
                fact_type=detected_fact,
                reason="out_of_scope",
            )

        if detected_fact in {"statement_download", "performance"}:
            return self._empty_result(
                scheme_id=detected_scheme,
                fact_type=detected_fact,
                reason=detected_fact,
            )

        if detected_fact == "lock_in" and not any(
            keyword in normalized for keyword in ("lock in", "lockin", "lock-in", "locking period")
        ):
            detected_fact = None

        if any(re.search(pattern, normalized) for pattern in PERFORMANCE_PATTERNS):
            if detected_fact != "lock_in":
                return self._empty_result(
                    scheme_id=detected_scheme,
                    fact_type=detected_fact,
                    reason="performance",
                )

        needs_clarification = (
            detected_scheme is None and detected_fact in SCHEME_SPECIFIC_FACTS
        )
        if needs_clarification:
            return self._empty_result(
                scheme_id=None,
                fact_type=detected_fact,
                needs_clarification=True,
                reason="clarify",
            )

        where = None
        if detected_scheme:
            where = {"scheme_id": {"$eq": detected_scheme}}

        raw_hits = self.indexer.query(query, top_k=10, where=where)
        scored: list[RetrievalHit] = []
        for raw in raw_hits:
            metadata = raw["metadata"]
            cosine = 1.0 - float(raw["distance"])
            overlap = lexical_overlap(query, raw["document"])
            boost = 0.10 if detected_fact and metadata.get("fact_type") == detected_fact else 0.0
            score = 0.75 * cosine + 0.25 * overlap + boost
            scored.append(
                RetrievalHit(
                    chunk_id=raw["id"],
                    scheme_id=metadata.get("scheme_id", ""),
                    scheme_name=metadata.get("scheme_name", ""),
                    section=metadata.get("section", ""),
                    fact_type=metadata.get("fact_type", ""),
                    chunk_type=metadata.get("chunk_type", ""),
                    text=raw["document"],
                    value=metadata.get("value"),
                    source_url=metadata.get("source_url", ""),
                    page_title=metadata.get("page_title", ""),
                    fetched_at=metadata.get("fetched_at", ""),
                    cosine_similarity=cosine,
                    lexical_overlap=overlap,
                    score=score,
                )
            )

        deduped: dict[tuple[str, str], RetrievalHit] = {}
        for hit in scored:
            key = (hit.section, hit.text)
            if key not in deduped or hit.score > deduped[key].score:
                deduped[key] = hit

        hits = tuple(
            sorted(deduped.values(), key=lambda item: item.score, reverse=True)[
                : (top_k or self.top_k)
            ]
        )
        top_score = hits[0].score if hits else 0.0
        below_threshold = top_score < self.score_threshold

        return RetrievalResult(
            hits=hits,
            top_score=top_score,
            below_threshold=below_threshold,
            scheme_id=detected_scheme,
            fact_type=detected_fact,
            ambiguous=False,
            needs_clarification=False,
            not_found_reason="below_threshold" if below_threshold else None,
        )
