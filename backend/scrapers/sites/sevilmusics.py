"""Scraper for sevilmusics.com (singles, remixes & curated playlists)."""

from backend.scrapers.base import WordPressInlineMusicScraper


class SevilMusicsScraper(WordPressInlineMusicScraper):
    id = "sevilmusics"
    name = "SevilMusics"
    domain = "sevilmusics.com"
    base_url = "https://sevilmusics.com"
    status = "active"
    description = "Direct web scraper for sevilmusics.com (singles, remixes & curated playlists)."
