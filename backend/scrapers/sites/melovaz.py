"""Scraper for melovaz.ir (foreign rock, pop-rock & playlists in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class MelovazScraper(WordPressMusicScraper):
    id = "melovaz"
    name = "Melovaz"
    domain = "melovaz.ir"
    base_url = "https://melovaz.ir"
    status = "active"
    description = "Direct web scraper for melovaz.ir (foreign rock, pop & playlists in 320 kbps)."
