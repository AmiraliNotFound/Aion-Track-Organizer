"""Scraper for pardismusici.com (Persian pop, singles & playlists in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class PardisMusicScraper(WordPressMusicScraper):
    id = "pardismusic"
    name = "PardisMusic"
    domain = "pardismusici.com"
    base_url = "https://pardismusici.com"
    status = "active"
    description = "Direct web scraper for pardismusici.com (Persian singles & playlists in 320 kbps)."
