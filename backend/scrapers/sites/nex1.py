"""Scraper for nex1.ir (singles & albums in 320/128 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class Nex1Scraper(WordPressMusicScraper):
    id = "nex1"
    name = "Nex1Music"
    domain = "nex1.ir"
    base_url = "https://nex1.ir"
    status = "active"
    description = "Direct web scraper for nex1.ir (singles & albums in 320/128 kbps)."
