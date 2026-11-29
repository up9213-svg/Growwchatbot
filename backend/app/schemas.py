"""Pydantic request/response schemas shared by the API and the RAG pipeline."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AnswerKind = Literal["fact", "refusal", "performance", "pii", "not_found", "clarify"]


class Citation(BaseModel):
    title: str
    url: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class ChatResponse(BaseModel):
    kind: AnswerKind
    answer: str
    citation: Citation
    last_updated: str
    scheme: str | None = None
    fact_type: str | None = None
    request_id: str


class HealthResponse(BaseModel):
    status: str
    collection: str
    chunk_count: int
    last_ingested: str | None
    model: str
    embedding_model: str


class SchemeInfo(BaseModel):
    id: str
    name: str
    category: str
    aliases: list[str]
    url: str


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
