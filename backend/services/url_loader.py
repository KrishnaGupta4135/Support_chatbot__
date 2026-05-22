"""Fetch a public URL and extract clean text for ingestion.

Used by the ``POST /api/documents/url`` endpoint so admins can ground the
chatbot in webpages (FAQs, knowledge-base articles, blog posts, etc.) without
manually downloading files.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.config import get_settings
from app.logger import get_logger

logger = get_logger("services.url_loader")


@dataclass
class FetchedURL:
    url: str
    title: str
    text: str
    content_type: str
    size_bytes: int


_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; NovaDesk-Bot/1.0; +https://novadesk.example.com/bot)"
    ),
    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def _strip_html(raw: str) -> tuple[str, str]:
    """Return (page_title, plain_text) using BeautifulSoup."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "lxml")

    # Drop chrome that's never useful as ingestion content.
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside", "form", "iframe"]):
        tag.decompose()

    title = (soup.title.string.strip() if soup.title and soup.title.string else "").strip()

    # Prefer <main> / <article> if the page tagged itself well, otherwise fall
    # back to the body. This drops most cookie banners and sidebars on
    # well-marked-up sites.
    root = soup.find("main") or soup.find("article") or soup.body or soup
    text = root.get_text(separator="\n", strip=True)

    # Collapse runs of blank lines.
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return title, "\n".join(lines)


def _validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must start with http:// or https://")
    if not parsed.hostname:
        raise ValueError("URL is missing a hostname.")
    # Block obvious SSRF-prone hosts. This is best-effort, not a substitute
    # for an outbound network policy in production.
    blocked_prefixes = ("localhost", "127.", "10.", "192.168.", "169.254.")
    host = parsed.hostname.lower()
    if host in {"localhost", "0.0.0.0"} or host.startswith(blocked_prefixes):
        raise ValueError(f"URL host {host!r} is blocked.")
    return url


def fetch_url(url: str) -> FetchedURL:
    """Fetch ``url`` and return its title + plain text content.

    Raises ``ValueError`` for invalid URLs and ``httpx.HTTPError`` for
    network/HTTP failures so the caller can return a sensible 4xx/5xx.
    """
    settings = get_settings()
    url = _validate_url(url)

    timeout = httpx.Timeout(settings.url_fetch_timeout_seconds)
    with httpx.Client(timeout=timeout, follow_redirects=True, headers=_DEFAULT_HEADERS) as client:
        resp = client.get(url)
        resp.raise_for_status()

    if len(resp.content) > settings.url_max_bytes:
        raise ValueError(
            f"Content is {len(resp.content)} bytes, exceeds limit of {settings.url_max_bytes}."
        )

    content_type = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    raw = resp.text or ""

    if "html" in content_type or raw.lstrip().startswith("<"):
        title, text = _strip_html(raw)
    elif content_type.startswith("text/") or content_type in ("application/json", ""):
        title = ""
        text = raw
    else:
        raise ValueError(f"Unsupported content-type: {content_type!r}")

    if not text.strip():
        raise ValueError("URL fetched but yielded no extractable text.")

    if not title:
        title = urlparse(url).netloc + urlparse(url).path

    return FetchedURL(
        url=url,
        title=title[:255],
        text=text,
        content_type=content_type or "text/html",
        size_bytes=len(resp.content),
    )


def supported() -> bool:
    """Cheap probe so admins can disable URL ingest by uninstalling bs4."""
    try:
        import bs4  # noqa: F401
    except ImportError:
        return False
    return True


__all__ = ["FetchedURL", "fetch_url", "supported"]
