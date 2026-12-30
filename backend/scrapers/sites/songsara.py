"""Scraper for songsara.net (foreign instrumental, rock, ambient & soundtrack archive)."""

from backend.scrapers.base import WordPressMusicScraper


class SongsaraScraper(WordPressMusicScraper):
    id = "songsara"
    name = "Songsara"
    domain = "songsara.net"
    base_url = "https://songsara.net"
    status = "active"
    description = "Direct web scraper for songsara.net (foreign instrumental, rock & soundtrack archive)."
