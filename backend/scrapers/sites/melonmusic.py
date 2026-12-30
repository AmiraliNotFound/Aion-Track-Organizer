"""Scraper for melonmusic.ir (singles, remixes & curated playlists)."""

from backend.scrapers.base import WordPressMusicScraper


class MelonMusicScraper(WordPressMusicScraper):
    id = "melonmusic"
    name = "MelonMusic"
    domain = "melonmusic.ir"
    base_url = "https://melonmusic.ir"
    status = "active"
    description = "Direct web scraper for melonmusic.ir (singles, remixes & curated playlists in 320/128 kbps)."
