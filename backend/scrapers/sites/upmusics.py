"""Scraper for upmusics.com (trending Persian pop & remixes in 320 kbps)."""

from backend.scrapers.base import WordPressInlineMusicScraper


class UpMusicsScraper(WordPressInlineMusicScraper):
    id = "upmusics"
    name = "UpMusics"
    domain = "upmusics.com"
    base_url = "https://upmusics.com"
    status = "active"
    description = "Direct web scraper for upmusics.com (trending Persian pop & remixes in 320 kbps)."
