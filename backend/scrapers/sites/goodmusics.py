"""Scraper for goodmusics.ir (Persian & international tracks in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class GoodMusicsScraper(WordPressMusicScraper):
    id = "goodmusics"
    name = "GoodMusics"
    domain = "goodmusics.ir"
    base_url = "https://goodmusics.ir"
    status = "active"
    description = "Direct web scraper for goodmusics.ir (Persian & foreign tracks in 320 kbps)."
