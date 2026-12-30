"""Scraper for teh-dl.ir (foreign & Persian tracks with lyrics in 320 kbps)."""

from backend.scrapers.base import WordPressMusicScraper


class TehDlScraper(WordPressMusicScraper):
    id = "teh_dl"
    name = "TehranDL"
    domain = "teh-dl.ir"
    base_url = "https://teh-dl.ir"
    status = "active"
    description = "Direct web scraper for teh-dl.ir (foreign & Persian MP3 320 kbps)."
