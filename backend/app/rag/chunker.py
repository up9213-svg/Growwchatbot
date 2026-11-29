"""RAG Stage 2 — Chunking.

Strategy: heading-aware section chunks + atomic fact chunks + table-row chunks.

Why:
- Scheme pages are semi-structured; key facts are label/value pairs.
- Atomic fact chunks give precise retrieval and a deterministic extractive path.
- Section chunks preserve context for synthesis.
- Table rows are kept only for small, useful tables (performance columns dropped).

MiniLM's maximum sequence length is 256 tokens, so chunks are capped at 220
tokens (prefix included) to avoid embedding truncation.

Every chunk text starts with the scheme and section so that a retrieved chunk
is self-describing: "HDFC ELSS Tax Saver Fund Direct Plan Growth — Exit load:
Nil".
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import tiktoken

from app.config import PROJECT_ROOT, CorpusPage
from app.rag.parser import ParsedPage, Table

try:
    _ENCODING = tiktoken.get_encoding("cl100k_base")
except Exception:  # pragma: no cover - offline fallback
    _ENCODING = None

MAX_TOKENS = 220
MAX_BODY_TOKENS = 195
MIN_SECTION_TOKENS = 20
MIN_PIECE_TOKENS = 10
OVERLAP_SENTENCES = 1
MAX_TABLE_ROWS = 20

EXCLUDED_SECTION_KEYWORDS = (
    "return calculator",
    "historic returns",
    "returns and rankings",
    "returns calculator",
    "compare similar funds",
    "understand terms",
    "holdings",
    "fund management",
    "fund performance",
    "also manages",
    "view details",
    "stamp duty",
    "tax implication",
    "taxation",
    "why invest",
    "how to invest",
    "list of hdfc mutual fund",
    "view mutual funds",
    "sip calculator",
    "brokerage calculator",
    "mutual funds screener",
    "track funds",
    "compare funds",
    "pricing",
    "blog",
    "credit",
    # Contact block: duplicates AMC facts and carries phone/e-mail details.
    "fund house",
    # Historical exit-load rows ("1% within 18 months") would compete with the
    # current atomic fact.
    "exit load",
)

EXCLUDED_HEADING_PREFIXES = (
    # The "About <scheme>" blurb reuses the AMC's total AUM as the scheme AUM
    # and repeats the AMC incorporation date, so it contradicts the fact chunks.
    "about hdfc",
)

NOISE_MARKERS = (
    "Stamp duty",
    "Tax implication",
    "Check past data",
    "View details",
    "Fund Performance",
    "Also manages these schemes",
    "1Y Returns",
    "Address",
)

EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_PATTERN = re.compile(r"\b0?\d{2,5}\s*[–-]\s*\d{6,8}\b")

ABBREVIATIONS = (
    "Mr.",
    "Mrs.",
    "Ms.",
    "Dr.",
    "Ltd.",
    "Co.",
    "Inc.",
    "Rs.",
    "No.",
    "vs.",
    "e.g.",
    "i.e.",
)

PERFORMANCE_HEADER_HINTS = ("return", "rating", "nav", "1y", "3y", "5y", "7y", "10y")
USEFUL_HEADER_HINTS = ("expense ratio", "exit load", "minimum", "fund size", "benchmark")

CHUNKS_JSONL = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"


@dataclass(frozen=True)
class Fact:
    fact_type: str
    label: str
    value: str
    section: str


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    page_id: str
    scheme_id: str
    scheme_name: str
    amc: str
    section: str
    fact_type: str
    chunk_type: str
    text: str
    value: str | None
    source_url: str
    page_title: str
    fetched_at: str
    token_count: int
    content_hash: str

    def to_dict(self) -> dict:
        return asdict(self)


def count_tokens(text: str) -> int:
    if _ENCODING is not None:
        return len(_ENCODING.encode(text))
    return len(text.split())


def slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return value[:40] or "section"


def content_hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _search(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return None
    return re.sub(r"\s+", " ", match.group(1)).strip(" .;,")


def extract_facts(page: CorpusPage, text: str) -> list[Fact]:
    """Extract the atomic facts the FAQ assistant is allowed to answer."""

    facts: list[Fact] = []

    if page.page_type == "amc":
        total_aum = _search(
            r"Total AUM \(as of end of last quarter\)\s*₹\s*([\d,]+(?:\.\d+)?)\s*Cr?",
            text,
        )
        if total_aum:
            facts.append(Fact("general", "Total AUM", f"₹{total_aum} Cr", "Key information"))

        incorporation = _search(
            r"Incorporation Date\s*(\d{2} [A-Z][a-z]{2} \d{4})", text
        )
        if incorporation:
            facts.append(
                Fact("general", "Incorporation date", incorporation, "Key information")
            )
        return facts

    expense = _search(r"Expense ratio\s*([0-9]+(?:\.[0-9]+)?%)", text)
    if expense:
        facts.append(Fact("expense_ratio", "Expense ratio", expense, "Expense ratio"))

    # Prefer the specific value ("Exit load of ...") over the glossary definition.
    exit_load = _search(
        r"Exit load of\s*(\d+(?:\.\d+)?%\s*(?:if redeemed within\s*\d+\s*(?:year|month)s?)?)",
        text,
    )
    if exit_load is None and re.search(r"Exit load\s+Nil\b", text, re.IGNORECASE):
        exit_load = "Nil"
    if exit_load is None:
        exit_load = _search(r"Exit load[:\s]+(\d+(?:\.\d+)?%)", text)
    if exit_load:
        facts.append(Fact("exit_load", "Exit load", exit_load, "Exit load"))

    min_sip = _search(r"Minimum SIP Investment is set to\s*₹\s*([\d,]+)", text)
    if min_sip is None:
        min_sip = _search(r"Min\. for SIP\s*₹\s*([\d,]+)", text)
    if min_sip:
        facts.append(Fact("min_sip", "Minimum SIP", f"₹{min_sip}", "Minimum investments"))

    min_lumpsum = _search(r"Minimum Lumpsum Investment is\s*₹\s*([\d,]+)", text)
    if min_lumpsum is None:
        min_lumpsum = _search(r"Min\. for 1st investment\s*₹\s*([\d,]+)", text)
    if min_lumpsum:
        facts.append(
            Fact("min_lumpsum", "Minimum lumpsum", f"₹{min_lumpsum}", "Minimum investments")
        )

    lock_in = _search(r"(\d+)\s*Y\s*Lock-in", text) or _search(
        r"(\d+)[- ]year lock-in", text
    )
    if lock_in:
        facts.append(Fact("lock_in", "Lock-in", f"{lock_in} years", "Lock-in"))

    risk = _search(r"rated\s+(Very High|High|Moderate|Low)\s+risk", text) or _search(
        r"(Very High|High|Moderate|Low)\s+Risk", text
    )
    if risk:
        facts.append(Fact("riskometer", "Risk level", risk, "Risk"))

    benchmark = _search(r"Fund benchmark\s+(.+?)\s+Scheme Information Document", text)
    if benchmark is None:
        benchmark = _search(
            r"Fund benchmark\s+([A-Za-z0-9 &.\-]{3,80}?(?:Total Return Index|TRI|Index))",
            text,
        )
    if benchmark:
        facts.append(Fact("benchmark", "Benchmark", benchmark, "Fund details"))

    aum = _search(r"Fund size \(AUM\)\s*₹\s*([\d,]+(?:\.\d+)?)\s*Cr", text)
    if aum:
        facts.append(
            Fact("scheme_basics", "Fund size (AUM)", f"₹{aum} Cr", "Fund details")
        )

    facts.append(Fact("scheme_basics", "Category", page.category, "Fund details"))

    statement = _search(
        r"([^.]{0,120}(?:download|obtain)[^.]{0,80}statement[^.]{0,120}\.)", text
    )
    if statement:
        facts.append(
            Fact("statement_download", "Statement download", statement, "Statement")
        )

    return facts


def is_excluded_section(heading: str) -> bool:
    lowered = heading.lower().strip()
    if lowered.startswith(EXCLUDED_HEADING_PREFIXES):
        return True
    return any(keyword in lowered for keyword in EXCLUDED_SECTION_KEYWORDS)


def strip_noise(text: str) -> str:
    for marker in NOISE_MARKERS:
        index = text.find(marker)
        if index >= 0:
            text = text[:index]
    return text.strip()


def redact_contacts(text: str) -> str:
    """Drop phone numbers and e-mail addresses from retrievable text."""

    text = EMAIL_PATTERN.sub("[email]", text)
    text = PHONE_PATTERN.sub("[phone]", text)
    return text


def _split_long_text(text: str, max_tokens: int) -> list[str]:
    words = text.split()
    pieces: list[str] = []
    current: list[str] = []

    for word in words:
        current.append(word)
        if count_tokens(" ".join(current)) >= max_tokens:
            pieces.append(" ".join(current))
            current = []
    if current:
        pieces.append(" ".join(current))
    return pieces


def _protect_abbreviations(text: str) -> str:
    """Keep sentence splitting from breaking after "Mr." or "Ltd."."""

    for abbreviation in ABBREVIATIONS:
        text = text.replace(abbreviation, abbreviation.replace(".", "\x00"))
    # Initials such as "H. T. Parekh" are not sentence boundaries.
    text = re.sub(r"\b([A-Z])\.", lambda m: m.group(1) + "\x00", text)
    return text


def _restore_abbreviations(text: str) -> str:
    return text.replace("\x00", ".")


def split_section(text: str, max_tokens: int = MAX_BODY_TOKENS) -> list[str]:
    protected = _protect_abbreviations(text)
    sentences = [
        _restore_abbreviations(s.strip())
        for s in re.split(r"(?<=[.!?])\s+", protected)
        if s.strip()
    ]
    if not sentences:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0

    for sentence in sentences:
        tokens = count_tokens(sentence)
        if tokens > max_tokens:
            if current:
                chunks.append(" ".join(current))
                current = []
                current_tokens = 0
            chunks.extend(_split_long_text(sentence, max_tokens))
            continue

        if current and current_tokens + tokens > max_tokens:
            chunks.append(" ".join(current))
            current = current[-OVERLAP_SENTENCES:] if OVERLAP_SENTENCES else []
            current_tokens = count_tokens(" ".join(current))

        current.append(sentence)
        current_tokens += tokens

    if current:
        chunks.append(" ".join(current))
    return chunks


def _kept_columns(headers: tuple[str, ...]) -> list[int]:
    kept: list[int] = []
    for index, header in enumerate(headers):
        lowered = header.lower()
        if any(hint in lowered for hint in PERFORMANCE_HEADER_HINTS):
            continue
        kept.append(index)
    return kept


def is_useful_table(table: Table) -> bool:
    headers = [header.lower() for header in table.headers]
    if not any(any(hint in header for hint in USEFUL_HEADER_HINTS) for header in headers):
        return False
    if len(table.rows) > MAX_TABLE_ROWS:
        return False
    return True


def format_table_row(table: Table, row: tuple[str, ...]) -> str:
    parts: list[str] = []
    for index in _kept_columns(table.headers):
        if index >= len(row):
            continue
        value = row[index].strip()
        if value:
            parts.append(f"{table.headers[index]}: {value}")
    return " | ".join(parts)


def _normalize_name(text: str) -> str:
    # "HDFC Flexi Cap Fund Direct Plan Growth" and "HDFC Flexi Cap Direct Plan
    # Growth" are the same scheme; the table drops the word "Fund".
    value = text.lower().replace("fund", " ")
    return re.sub(r"\s+", " ", value).strip()


def rows_for_page(page: CorpusPage, table: Table) -> list[tuple[str, ...]]:
    """Keep only rows that describe this page's own scheme.

    The only tables on these pages are the AMC scheme list and "similar funds"
    comparisons that name other AMCs. Rows for other funds are out of scope and
    would let retrieval answer about funds outside the frozen corpus.
    """

    if page.page_type == "amc":
        return []

    target = _normalize_name(page.scheme_name)
    return [
        row
        for row in table.rows
        if row and any(target in _normalize_name(cell) for cell in row)
    ]


def build_chunks(
    page: CorpusPage,
    parsed: ParsedPage,
    *,
    fetched_at: str,
    page_title: str,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    counter = 0

    def add(
        section: str,
        fact_type: str,
        chunk_type: str,
        text: str,
        value: str | None = None,
    ) -> None:
        nonlocal counter
        text = redact_contacts(re.sub(r"\s+", " ", text).strip())
        if not text:
            return
        # Self-describing text: the scheme and section travel with the body so a
        # retrieved chunk is unambiguous without extra metadata.
        if text.lower().startswith(section.lower()):
            prefix = f"{page.scheme_name} — "
        else:
            prefix = f"{page.scheme_name} — {section}: "
        words = text.split()
        while words and count_tokens(prefix + " ".join(words)) > MAX_TOKENS:
            words.pop()
        full_text = prefix + " ".join(words)
        counter += 1
        chunks.append(
            Chunk(
                chunk_id=f"{page.page_id}::{slug(section)}::{counter:03d}",
                page_id=page.page_id,
                scheme_id=page.scheme_id,
                scheme_name=page.scheme_name,
                amc="HDFC Mutual Fund",
                section=section,
                fact_type=fact_type,
                chunk_type=chunk_type,
                text=full_text,
                value=value,
                source_url=page.url,
                page_title=page_title,
                fetched_at=fetched_at,
                token_count=count_tokens(full_text),
                content_hash=content_hash(full_text),
            )
        )

    for fact in extract_facts(page, parsed.text):
        add(fact.section, fact.fact_type, "fact", f"{fact.label}: {fact.value}", fact.value)

    for section in parsed.sections:
        if is_excluded_section(section.heading):
            continue
        text = strip_noise(section.text)
        if count_tokens(text) < MIN_SECTION_TOKENS:
            continue
        for piece in split_section(text):
            if count_tokens(piece) < MIN_PIECE_TOKENS:
                continue
            add(section.heading, "general", "section", piece)

    for table in parsed.tables:
        if not is_useful_table(table):
            continue
        for row in rows_for_page(page, table)[:MAX_TABLE_ROWS]:
            text = format_table_row(table, row)
            if count_tokens(text) < 8:
                continue
            add("Table", "general", "table_row", text)

    return chunks


def write_chunks_jsonl(chunks: list[Chunk]) -> Path:
    CHUNKS_JSONL.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(
        json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n" for chunk in chunks
    )
    temp = CHUNKS_JSONL.with_name(CHUNKS_JSONL.name + ".tmp")
    temp.write_text(payload, encoding="utf-8")
    temp.replace(CHUNKS_JSONL)
    return CHUNKS_JSONL
