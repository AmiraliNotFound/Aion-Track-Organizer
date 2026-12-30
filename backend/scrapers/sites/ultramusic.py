"""Scraper for ultramusic.ir (international/foreign albums & singles in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class UltraMusicScraper(WordPressMusicScraper):
    id = "ultramusic"
    name = "UltraMusic"
    domain = "ultramusic.ir"
    base_url = "https://ultramusic.ir"
    status = "active"
    description = "Direct web scraper for ultramusic.ir (international albums & singles in 320 kbps)."
