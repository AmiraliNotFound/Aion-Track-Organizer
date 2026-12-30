"""Scraper for beatmastering.ir (singles, remixes & 320 kbps MP3s)."""

from backend.scrapers.base import WordPressMusicScraper


class BeatMasteringScraper(WordPressMusicScraper):
    id = "beatmastering"
    name = "BeatMastering"
    domain = "beatmastering.ir"
    base_url = "https://beatmastering.ir"
    status = "active"
    description = "Direct web scraper for beatmastering.ir (singles, remixes & 320 kbps MP3s)."
