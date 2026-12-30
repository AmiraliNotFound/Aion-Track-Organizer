"""Scraper for bir-music.com (Persian pop & rap in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class BirMusicScraper(WordPressMusicScraper):
    id = "bir_music"
    name = "BirMusic"
    domain = "bir-music.com"
    base_url = "https://bir-music.com"
    status = "active"
    description = "Direct web scraper for bir-music.com (Persian pop & rap in 320 kbps)."
