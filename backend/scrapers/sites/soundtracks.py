"""Scraper for soundtracks.ir (movie soundtracks, orchestral & instrumental MP3s)."""

from backend.scrapers.base import HtmlSearchCardScraper


class SoundtracksScraper(HtmlSearchCardScraper):
    id = "soundtracks"
    name = "Soundtracks"
    domain = "soundtracks.ir"
    base_url = "https://soundtracks.ir"
    status = "active"
    description = "Direct HTML scraper for soundtracks.ir (soundtracks & instrumental MP3s)."
