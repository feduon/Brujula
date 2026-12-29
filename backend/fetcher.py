from __future__ import annotations

import calendar
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from backend.models import RawArticleItem, SourceFeed


USER_AGENT = "BrujulaBot/1.0 (+https://github.com/brujula-editorial; E-Ink Geopolitics Digest)"

NOISE_PATTERNS = re.compile(
    r"\b("
    r"horoscope|horóscopo|loter[ií]a|lottery|powerball|mega\s*millions|"
    r"kardashian|red\s*carpet|alfombra\s*roja|love\s*island|bachelor|"
    r"celebrity\s*gossip|prensa\s*rosa|wordle\s*hint|crossword|"
    r"premier\s*league\s*highlights|fantasy\s*football|nba\s*scores|"
    r"nfl\s*odds|betting\s*tips|promo\s*code|black\s*friday\s*deal|"
    r"best\s*amazon\s*deals"
    r")\b",
    re.IGNORECASE,
)


def load_sources(config_path: Path) -> List[SourceFeed]:
    """Load curated RSS sources from config/sources.json."""
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "sources" in raw:
        raw = raw["sources"]
    return [SourceFeed.model_validate(item) for item in raw]


def _clean_html(text: str, max_chars: int = 520) -> str:
    """Strip HTML tags and collapse whitespace to clean plain text."""
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    cleaned = " ".join(soup.get_text(separator=" ").split())
    if len(cleaned) > max_chars:
        cleaned = cleaned[: max_chars - 1].rsplit(" ", 1)[0] + "…"
    return cleaned


def _parse_entry_datetime(entry: dict) -> Optional[datetime]:
    """Convert feedparser struct_time fields to a timezone-aware UTC datetime."""
    parsed_time = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed_time:
        return None
    try:
        timestamp = calendar.timegm(parsed_time)
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def _is_noise(title: str, summary: str) -> bool:
    """Return True if an entry looks like local sports scores, celebrity gossip, or deals."""
    combined = f"{title} {summary}"
    return bool(NOISE_PATTERNS.search(combined))


def _fetch_single_feed(
    feed: SourceFeed,
    cutoff_utc: datetime,
    timeout_seconds: int = 8,
    max_per_feed: int = 12,
) -> Tuple[str, List[RawArticleItem], Optional[str]]:
    """Fetch and normalize recent entries from a single RSS feed with strict fault tolerance."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    try:
        response = requests.get(feed.url, headers=headers, timeout=timeout_seconds)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
    except Exception as exc:
        return feed.name, [], f"{type(exc).__name__}: {exc}"

    items: List[RawArticleItem] = []
    seen_urls = set()
    for entry in parsed.entries:
        title = _clean_html(entry.get("title", ""), max_chars=240)
        url = (entry.get("link") or "").strip()
        if not title or not url:
            continue
        parsed_url = urlparse(url)
        if parsed_url.scheme not in ("http", "https"):
            continue
        if url in seen_urls:
            continue

        published_dt = _parse_entry_datetime(entry)
        if published_dt is not None and published_dt < cutoff_utc:
            continue

        raw_summary = (
            entry.get("summary")
            or entry.get("description")
            or (entry.get("content")[0].get("value") if entry.get("content") else "")
        )
        summary = _clean_html(raw_summary, max_chars=480)
        if _is_noise(title, summary):
            continue

        seen_urls.add(url)
        published_iso = (
            published_dt.isoformat()
            if published_dt is not None
            else datetime.now(timezone.utc).isoformat()
        )
        items.append(
            RawArticleItem(
                title=title,
                summary=summary or title,
                url=url,
                published_iso=published_iso,
                source_name=feed.name,
                country=feed.country,
                political_bias=feed.political_bias,
                geo_lens=feed.geo_lens,
                category_hint=feed.category_hint,
            )
        )
        if len(items) >= max_per_feed:
            break

    return feed.name, items, None


def fetch_all_sources(
    sources: List[SourceFeed],
    window_hours: int = 36,
    timeout_seconds: int = 8,
    max_per_feed: int = 12,
    max_workers: int = 10,
) -> Tuple[List[RawArticleItem], List[str]]:
    """Concurrently fetch all configured RSS feeds, skipping failing ones safely."""
    cutoff_utc = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    collected: List[RawArticleItem] = []
    warnings: List[str] = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(
                _fetch_single_feed,
                feed,
                cutoff_utc,
                timeout_seconds,
                max_per_feed,
            ): feed
            for feed in sources
        }
        for future in as_completed(futures):
            feed_name, items, err = future.result()
            if err:
                warnings.append(f"[RSS OMITIDO] {feed_name}: {err}")
            else:
                collected.extend(items)

    # Sort newest first and deduplicate identical title+source collisions
    collected.sort(key=lambda item: item.published_iso, reverse=True)
    unique_items: List[RawArticleItem] = []
    seen_keys = set()
    for item in collected:
        norm_title = re.sub(r"\W+", " ", item.title.lower()).strip()
        key = (item.source_name, norm_title)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        item.index = len(unique_items)
        unique_items.append(item)

    return unique_items, warnings
