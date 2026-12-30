"""Scraper for nicmusic.net (foreign pop, trending & Persian 320 kbps archive)."""

from backend.scrapers.base import WordPressMusicScraper


class NicMusicScraper(WordPressMusicScraper):
    id = "nicmusic"
    name = "NicMusic"
    domain = "nicmusic.net"
    base_url = "https://nicmusic.net"
    status = "active"
    description = "Direct web scraper for nicmusic.net (foreign pop, trending & Persian 320 kbps archive)."
