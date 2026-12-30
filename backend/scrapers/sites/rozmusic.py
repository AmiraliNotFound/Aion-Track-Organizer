"""Scraper for rozmusic.com (fast single-request 320 kbps HTML search)."""

from backend.scrapers.base import HtmlSearchCardScraper


class RozMusicScraper(HtmlSearchCardScraper):
    id = "rozmusic"
    name = "RozMusic"
    domain = "rozmusic.com"
    base_url = "https://rozmusic.com"
    status = "active"
    description = "Direct HTML scraper for rozmusic.com (fast single-request 320 kbps search)."
