"""Scraper for musics-mehr.com (inline 320 kbps singles & discographies)."""

from backend.scrapers.base import WordPressInlineMusicScraper


class MusicsMehrScraper(WordPressInlineMusicScraper):
    id = "musics_mehr"
    name = "MusicsMehr"
    domain = "musics-mehr.com"
    base_url = "https://musics-mehr.com"
    status = "active"
    description = "Direct web scraper for musics-mehr.com (singles, discographies & playlists in 320 kbps)."
