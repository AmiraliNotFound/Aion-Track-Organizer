"""Scraper for musicdagh.ir (foreign rock collections & full albums in 320 kbps)."""

from backend.scrapers.base import WordPressInlineMusicScraper


class MusicDaghScraper(WordPressInlineMusicScraper):
    id = "musicdagh"
    name = "MusicDagh"
    domain = "musicdagh.ir"
    base_url = "https://musicdagh.ir"
    status = "active"
    description = "Direct web scraper for musicdagh.ir (foreign rock & classic collections in 320 kbps)."
