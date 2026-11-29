"""Application configuration and the frozen corpus definition."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> GrowwChatbot/
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class CorpusPage(BaseModel):
    """A single allowlisted public page in the corpus."""

    page_id: str
    scheme_id: str
    scheme_name: str
    page_type: str  # "amc" | "scheme"
    category: str
    url: str


# The corpus is frozen: exactly these five public Groww pages.
# Do not crawl internal links or add third-party sources.
CORPUS_PAGES: tuple[CorpusPage, ...] = (
    CorpusPage(
        page_id="amc-hdfc",
        scheme_id="amc-hdfc",
        scheme_name="HDFC Mutual Fund",
        page_type="amc",
        category="AMC overview",
        url="https://groww.in/mutual-funds/amc/hdfc-mutual-funds",
    ),
    CorpusPage(
        page_id="hdfc-large-cap",
        scheme_id="hdfc-large-cap",
        scheme_name="HDFC Large Cap Fund Direct Growth",
        page_type="scheme",
        category="Large Cap",
        url="https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth",
    ),
    CorpusPage(
        page_id="hdfc-flexi-cap",
        scheme_id="hdfc-flexi-cap",
        scheme_name="HDFC Flexi Cap Fund Direct Plan Growth",
        page_type="scheme",
        category="Flexi Cap",
        url="https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth",
    ),
    CorpusPage(
        page_id="hdfc-elss",
        scheme_id="hdfc-elss",
        scheme_name="HDFC ELSS Tax Saver Fund Direct Plan Growth",
        page_type="scheme",
        category="ELSS",
        url="https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth",
    ),
    CorpusPage(
        page_id="hdfc-mid-cap",
        scheme_id="hdfc-mid-cap",
        scheme_name="HDFC Mid Cap Fund Direct Growth",
        page_type="scheme",
        category="Mid Cap",
        url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
    ),
)

# Aliases used by the UI and, later, by retrieval-time scheme detection.
SCHEME_ALIASES: dict[str, tuple[str, ...]] = {
    "hdfc-large-cap": ("large cap", "large-cap", "largecap"),
    "hdfc-flexi-cap": ("flexi cap", "flexi-cap", "flexicap", "equity fund", "hdfc equity"),
    "hdfc-elss": ("elss", "tax saver", "tax saving", "tax-saving"),
    "hdfc-mid-cap": ("mid cap", "mid-cap", "midcap"),
}


def normalize_url(url: str) -> str:
    return url.strip().rstrip("/").lower()


def get_corpus_page(url: str) -> CorpusPage | None:
    """Return the corpus page for an exact allowlisted URL, else None."""

    target = normalize_url(url)
    for page in CORPUS_PAGES:
        if normalize_url(page.url) == target:
            return page
    return None


def is_allowed_url(url: str) -> bool:
    return get_corpus_page(url) is not None


def assert_allowed_url(url: str) -> CorpusPage:
    """Fail closed when a URL is not one of the five frozen corpus pages."""

    page = get_corpus_page(url)
    if page is None:
        raise ValueError(
            f"URL is not in the frozen corpus allowlist: {url!r}. "
            "Only the five pages in CORPUS_PAGES may be loaded."
        )
    return page


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Groww MF FAQ (Demo)"
    app_env: str = "dev"

    # LLM (server-side only)
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"

    # Embeddings / vector store
    embedding_model: str = "all-MiniLM-L6-v2"
    chroma_dir: Path = PROJECT_ROOT / "data" / "chroma"
    chroma_collection: str = "hdfc_mf_faq"

    # Retrieval
    top_k: int = 6
    score_threshold: float = 0.25

    # Answer policy
    max_answer_sentences: int = 3
    max_input_chars: int = 1000

    # Approved outbound links
    educational_url: str = "https://investor.sebi.gov.in/"
    factsheet_url: str = "https://www.hdfcfund.com/"
    allowed_source_hosts: str = "groww.in"

    # Web
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    @field_validator("chroma_dir", mode="before")
    @classmethod
    def _resolve_chroma_dir(cls, value: str | Path) -> Path:
        # `.env` uses a repo-root-relative path; the API and tests start from
        # different working directories, so anchor it here.
        path = Path(value)
        return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def allowed_source_host_list(self) -> list[str]:
        return [item.strip().lower() for item in self.allowed_source_hosts.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
