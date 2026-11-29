"""Internal answer contract between generation, validation, and the API."""

from __future__ import annotations

from dataclasses import dataclass, field

ALLOWED_KINDS = frozenset({"fact", "refusal", "performance", "pii", "not_found", "clarify"})


@dataclass
class AnswerPayload:
    kind: str
    answer: str
    citation_url: str
    citation_title: str
    last_updated: str
    used_chunk_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "AnswerPayload":
        return cls(
            kind=str(data.get("kind", "")),
            answer=str(data.get("answer", "")),
            citation_url=str(data.get("citation_url", "")),
            citation_title=str(data.get("citation_title", "")),
            last_updated=str(data.get("last_updated", "")),
            used_chunk_ids=[str(item) for item in data.get("used_chunk_ids", []) or []],
        )

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "answer": self.answer,
            "citation_url": self.citation_url,
            "citation_title": self.citation_title,
            "last_updated": self.last_updated,
            "used_chunk_ids": list(self.used_chunk_ids),
        }
