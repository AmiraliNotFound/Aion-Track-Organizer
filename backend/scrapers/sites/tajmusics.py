"""Scraper for tajmusics.com (single-request HTML search cards)."""

from backend.scrapers.base import HtmlSearchCardScraper


class TajMusicsScraper(HtmlSearchCardScraper):
    id = "tajmusics"
    name = "TajMusics"
    domain = "tajmusics.com"
    base_url = "https://tajmusics.com"
    status = "active"
    description = "Direct HTML scraper for tajmusics.com (single-request 320 kbps MP3 search)."
