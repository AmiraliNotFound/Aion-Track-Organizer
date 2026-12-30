"""Scraper for musicdel.ir (new Persian releases in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class MusicDelScraper(WordPressMusicScraper):
    id = "musicdel"
    name = "MusicDel"
    domain = "musicdel.ir"
    base_url = "https://musicdel.ir"
    status = "active"
    description = "Direct web scraper for musicdel.ir (new Persian releases in 320 kbps)."
