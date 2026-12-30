"""Scraper for aftabmusic.com (inline 320 kbps singles & albums)."""

from backend.scrapers.base import WordPressInlineMusicScraper


class AftabMusicScraper(WordPressInlineMusicScraper):
    id = "aftabmusic"
    name = "AftabMusic"
    domain = "aftabmusic.com"
    base_url = "https://aftabmusic.com"
    status = "active"
    description = "Direct web scraper for aftabmusic.com (singles, albums & remixes in 320/128 kbps)."
