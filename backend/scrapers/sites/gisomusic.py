"""Scraper for gisomusic.com (single-request HTML search cards)."""

from backend.scrapers.base import HtmlSearchCardScraper


class GisoMusicScraper(HtmlSearchCardScraper):
    id = "gisomusic"
    name = "GisoMusic"
    domain = "gisomusic.com"
    base_url = "https://gisomusic.com"
    status = "active"
    description = "Direct HTML scraper for gisomusic.com (single-request 320 kbps MP3 search)."
