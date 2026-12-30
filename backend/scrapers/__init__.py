"""
Public API for the modular backend.scrapers package.

Each website scraper lives in its own file under backend/scrapers/sites/.
"""

from typing import Any, Dict, List, Optional

from backend.scrapers.aggregator import (
    is_same_song,
    search_all_active_providers,
    song_quality_rank,
)
from backend.scrapers.artist_resolver import resolve_artist_name
from backend.scrapers.base import (
    DEFAULT_HEADERS,
    BaseMusicScraper,
    HtmlSearchCardScraper,
    WordPressInlineMusicScraper,
    WordPressMusicScraper,
    encode_media_url,
)
from backend.scrapers.library_matcher import (
    annotate_existing_in_library,
    download_scraped_track,
)
from backend.scrapers.sites import PROVIDERS


def list_providers() -> List[Dict[str, Any]]:
    return [p.to_info() for p in PROVIDERS.values()]


def get_provider(provider_id: str) -> Optional[BaseMusicScraper]:
    return PROVIDERS.get((provider_id or "").strip().lower())


__all__ = [
    "DEFAULT_HEADERS",
    "PROVIDERS",
    "BaseMusicScraper",
    "WordPressMusicScraper",
    "WordPressInlineMusicScraper",
    "HtmlSearchCardScraper",
    "list_providers",
    "get_provider",
    "search_all_active_providers",
    "resolve_artist_name",
    "is_same_song",
    "song_quality_rank",
    "annotate_existing_in_library",
    "download_scraped_track",
    "encode_media_url",
]
