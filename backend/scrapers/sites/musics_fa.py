"""Scraper for musics-fa.com (large Persian 320 kbps archive)."""

from backend.scrapers.base import WordPressInlineMusicScraper


class MusicsFaScraper(WordPressInlineMusicScraper):
    id = "musics_fa"
    name = "MusicsFa"
    domain = "musics-fa.com"
    base_url = "https://musics-fa.com"
    status = "active"
    description = "Direct web scraper for musics-fa.com (large Persian 320 kbps archive)."
