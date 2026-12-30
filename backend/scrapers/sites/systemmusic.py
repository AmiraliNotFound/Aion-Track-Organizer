"""Scraper for systemmusic.ir (singles & 320 kbps MP3s)."""

from backend.scrapers.base import WordPressMusicScraper


class SystemMusicScraper(WordPressMusicScraper):
    id = "systemmusic"
    name = "SystemMusic"
    domain = "systemmusic.ir"
    base_url = "https://systemmusic.ir"
    status = "active"
    description = "Direct web scraper for systemmusic.ir (singles & 320 kbps MP3s)."
