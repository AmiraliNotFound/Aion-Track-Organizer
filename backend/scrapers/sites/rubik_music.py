"""Scraper for rubik-music.com (single-request HTML search cards)."""

from backend.scrapers.base import HtmlSearchCardScraper


class RubikMusicScraper(HtmlSearchCardScraper):
    id = "rubik_music"
    name = "RubikMusic"
    domain = "rubik-music.com"
    base_url = "https://rubik-music.com"
    status = "active"
    description = "Direct HTML scraper for rubik-music.com (single-request 320 kbps MP3 search)."
