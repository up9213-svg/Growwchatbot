"""HTML parsing for the frozen corpus.

Produces a linear text view, heading-based sections, and tables. The parser is
deliberately tolerant: Groww's markup is heavily nested and class names are
hashed, so we rely on document order and headings rather than CSS selectors.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, NavigableString, Tag

REMOVE_TAGS = (
    "script",
    "style",
    "noscript",
    "svg",
    "img",
    "iframe",
    "nav",
    "footer",
    "aside",
    "form",
)

BOILERPLATE_CLASS_HINTS = (
    "cookie",
    "consent",
    "download-app",
    "app-banner",
    "navbar",
    "nav-menu",
    "footer",
)


@dataclass(frozen=True)
class Section:
    heading: str
    text: str


@dataclass(frozen=True)
class Table:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass
class ParsedPage:
    title: str
    text: str
    headings: list[str]
    sections: list[Section]
    tables: list[Table]


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def clean_soup(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html, "lxml")

    for tag in soup(REMOVE_TAGS):
        tag.decompose()

    for tag in soup.find_all(True):
        # Decomposing a parent leaves its descendants in this snapshot with no
        # attributes; skip them instead of re-reading a detached tag.
        if tag.attrs is None:
            continue
        classes = " ".join(tag.get("class", [])).lower()
        if any(hint in classes for hint in BOILERPLATE_CLASS_HINTS):
            tag.decompose()

    return soup


def content_root(soup: BeautifulSoup) -> Tag | None:
    """The page's real content starts at its h1, after the site navigation."""

    return soup.find("h1")


def page_text(soup: BeautifulSoup) -> str:
    h1 = content_root(soup)
    if h1 is None:
        return clean_text(soup.get_text(" ", strip=True))

    parts = [clean_text(h1.get_text(" ", strip=True))]
    for string in h1.find_all_next(string=True):
        value = str(string).strip()
        if value:
            parts.append(value)
    return clean_text(" ".join(parts))


def extract_headings(soup: BeautifulSoup) -> list[str]:
    h1 = content_root(soup)
    tags = h1.find_all_next(["h2", "h3", "h4"]) if h1 else soup.find_all(["h1", "h2", "h3", "h4"])

    headings: list[str] = []
    for tag in tags:
        text = clean_text(tag.get_text(" ", strip=True))
        if text and text not in headings:
            headings.append(text)
    return headings


def _is_inside(node: Tag | NavigableString, ancestor: Tag) -> bool:
    parent = node.parent if isinstance(node, NavigableString) else node
    return parent is not None and (parent is ancestor or ancestor in parent.parents)


def extract_sections(soup: BeautifulSoup) -> list[Section]:
    h1 = content_root(soup)
    headings = (
        h1.find_all_next(["h2", "h3", "h4"]) if h1 else soup.find_all(["h2", "h3", "h4"])
    )

    sections: list[Section] = []
    seen: set[tuple[str, str]] = set()

    for heading in headings:
        heading_text = clean_text(heading.get_text(" ", strip=True))
        if not heading_text:
            continue

        parts: list[str] = []
        for element in heading.next_elements:
            if element is heading:
                continue

            if isinstance(element, Tag):
                if heading in element.parents:
                    continue
                if element.name in {"h1", "h2", "h3", "h4"}:
                    break
            elif isinstance(element, NavigableString):
                if _is_inside(element, heading):
                    continue
                value = str(element).strip()
                if value:
                    parts.append(value)

        text = clean_text(" ".join(parts))
        if len(text) < 30:
            continue

        key = (heading_text.lower(), text[:120])
        if key in seen:
            continue
        seen.add(key)
        sections.append(Section(heading=heading_text, text=text))

    return sections


def extract_tables(soup: BeautifulSoup) -> list[Table]:
    tables: list[Table] = []

    for table in soup.find_all("table"):
        headers = tuple(clean_text(th.get_text(" ", strip=True)) for th in table.find_all("th"))
        if not headers:
            continue

        rows: list[tuple[str, ...]] = []
        for row in table.find_all("tr"):
            cells = tuple(
                clean_text(cell.get_text(" ", strip=True))
                for cell in row.find_all(["td", "th"])
            )
            if not cells or cells == headers:
                continue
            if not any(cells):
                continue
            rows.append(cells)

        if rows:
            tables.append(Table(headers=headers, rows=tuple(rows)))

    return tables


def parse_page(html: str) -> ParsedPage:
    soup = clean_soup(html)
    title = clean_text(soup.title.get_text(" ", strip=True)) if soup.title else ""

    return ParsedPage(
        title=title,
        text=page_text(soup),
        headings=extract_headings(soup),
        sections=extract_sections(soup),
        tables=extract_tables(soup),
    )
