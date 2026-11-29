"""RAG Stage 1 — Loading.

Snapshots exactly the five allowlisted public Groww pages. No link crawling,
no third-party sources. The raw HTML is kept so the demo is reproducible even
if the live pages change later.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from app.config import CORPUS_PAGES, PROJECT_ROOT, CorpusPage, assert_allowed_url

logger = logging.getLogger(__name__)

USER_AGENT = "GrowwChatbotDemo/0.1 (educational, facts-only FAQ)"
ROBOTS_URL = "https://groww.in/robots.txt"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PAGES_JSONL = PROCESSED_DIR / "pages.jsonl"

FETCH_TIMEOUT_SECONDS = 25.0
POLITE_DELAY_SECONDS = 1.0


class ManualFetchRequired(RuntimeError):
    """Raised when robots.txt or the site blocks automated fetching."""


class CorpusFetchError(RuntimeError):
    """Raised when a corpus page cannot be fetched or looks invalid."""


@dataclass(frozen=True)
class PageRecord:
    page_id: str
    scheme_id: str
    scheme_name: str
    amc: str
    page_type: str
    category: str
    url: str
    title: str
    fetched_at: str
    http_status: int
    content_hash: str
    raw_path: str
    final_url: str
    byte_size: int

    def to_dict(self) -> dict:
        return asdict(self)


def sha256_hex(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def extract_title(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    return ""


def snapshot_paths(page: CorpusPage) -> tuple[Path, Path]:
    return (
        RAW_DIR / f"{page.page_id}.html",
        RAW_DIR / f"{page.page_id}.meta.json",
    )


def load_cached(page: CorpusPage) -> PageRecord | None:
    """Return a valid cached snapshot, or None if missing/corrupt/stale."""

    html_path, meta_path = snapshot_paths(page)
    if not html_path.exists() or not meta_path.exists():
        return None

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        content = html_path.read_bytes()
    except (OSError, json.JSONDecodeError):
        return None

    if meta.get("url") != page.url:
        return None
    if meta.get("content_hash") != sha256_hex(content):
        return None

    try:
        return PageRecord(**meta)
    except TypeError:
        return None


def _robots_parser(client: httpx.Client) -> RobotFileParser:
    parser = RobotFileParser()
    parser.set_url(ROBOTS_URL)

    try:
        response = client.get(ROBOTS_URL)
        response.raise_for_status()
        parser.parse(response.text.splitlines())
    except httpx.HTTPError as exc:
        raise ManualFetchRequired(
            "Could not read robots.txt. Refusing to fetch automatically; "
            "save the page manually and ingest the saved HTML."
        ) from exc

    return parser


def _get_with_retry(client: httpx.Client, url: str) -> httpx.Response:
    last_error: Exception | None = None

    for attempt in range(2):
        try:
            response = client.get(url)
            if response.status_code >= 500 and attempt == 0:
                time.sleep(1.0)
                continue
            return response
        except httpx.RequestError as exc:
            last_error = exc
            if attempt == 0:
                time.sleep(1.0)
                continue
            raise

    raise CorpusFetchError(f"Request failed after retry: {last_error}")


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def fetch_page(
    page: CorpusPage,
    *,
    client: httpx.Client | None = None,
    robots: RobotFileParser | None = None,
    force: bool = False,
) -> PageRecord:
    """Fetch one allowlisted page and persist its snapshot + metadata."""

    assert_allowed_url(page.url)

    if not force:
        cached = load_cached(page)
        if cached is not None:
            logger.info("Using cached snapshot for %s", page.page_id)
            return cached

    owns_client = client is None
    http = client or httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        timeout=FETCH_TIMEOUT_SECONDS,
        follow_redirects=True,
    )

    try:
        robot_parser = robots or _robots_parser(http)
        if not robot_parser.can_fetch(USER_AGENT, page.url):
            raise ManualFetchRequired(
                f"robots.txt disallows {page.url}. Use a manual snapshot instead."
            )

        response = _get_with_retry(http, page.url)
        if response.status_code != 200:
            raise CorpusFetchError(
                f"Unexpected HTTP {response.status_code} for {page.url}"
            )

        final_host = (urlparse(str(response.url)).hostname or "").lower()
        if final_host not in {"groww.in", "www.groww.in"}:
            raise CorpusFetchError(
                f"Refusing a redirect outside groww.in: {response.url}"
            )

        html = response.text
        if len(html) < 5_000:
            raise CorpusFetchError(
                f"Page looks suspiciously small ({len(html)} chars): {page.url}"
            )

        title = extract_title(html) or page.scheme_name
        html_path, meta_path = snapshot_paths(page)
        _atomic_write(html_path, response.content)

        record = PageRecord(
            page_id=page.page_id,
            scheme_id=page.scheme_id,
            scheme_name=page.scheme_name,
            amc="HDFC Mutual Fund",
            page_type=page.page_type,
            category=page.category,
            url=page.url,
            title=title,
            fetched_at=utc_now_iso(),
            http_status=response.status_code,
            content_hash=sha256_hex(response.content),
            raw_path=str(html_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            final_url=str(response.url),
            byte_size=len(response.content),
        )
        _atomic_write(
            meta_path,
            json.dumps(record.to_dict(), indent=2, ensure_ascii=False).encode("utf-8"),
        )
        logger.info("Fetched %s (%d bytes)", page.page_id, record.byte_size)
        return record
    finally:
        if owns_client:
            http.close()


def fetch_all(
    pages: tuple[CorpusPage, ...] = CORPUS_PAGES,
    *,
    force: bool = False,
) -> tuple[list[PageRecord], list[tuple[CorpusPage, str]]]:
    """Fetch all pages politely, returning records and per-page errors."""

    records: list[PageRecord] = []
    errors: list[tuple[CorpusPage, str]] = []

    with httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        timeout=FETCH_TIMEOUT_SECONDS,
        follow_redirects=True,
    ) as client:
        try:
            robots = _robots_parser(client)
        except ManualFetchRequired as exc:
            return [], [(page, str(exc)) for page in pages]

        for index, page in enumerate(pages):
            try:
                records.append(fetch_page(page, client=client, robots=robots, force=force))
            except Exception as exc:  # noqa: BLE001 - report per page, keep going
                logger.error("Failed to fetch %s: %s", page.page_id, exc)
                errors.append((page, str(exc)))

            if index < len(pages) - 1:
                time.sleep(POLITE_DELAY_SECONDS)

    return records, errors


def write_pages_jsonl(records: list[PageRecord]) -> Path:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    payload = "".join(
        json.dumps(record.to_dict(), ensure_ascii=False) + "\n" for record in records
    )
    temp = PAGES_JSONL.with_name(PAGES_JSONL.name + ".tmp")
    temp.write_text(payload, encoding="utf-8")
    temp.replace(PAGES_JSONL)
    return PAGES_JSONL
