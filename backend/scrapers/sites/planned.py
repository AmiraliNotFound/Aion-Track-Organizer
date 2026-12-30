"""Planned / restricted music sites kept in the registry for future reference."""

from backend.scrapers.base import BaseMusicScraper


class JamendoScraper(BaseMusicScraper):
    id = "jamendo"
    name = "Jamendo"
    domain = "jamendo.com"
    base_url = "https://www.jamendo.com"
    status = "planned"
    description = "Requires a registered Jamendo API client ID — kept for future reference."


class BandcampScraper(BaseMusicScraper):
    id = "bandcamp"
    name = "Bandcamp"
    domain = "bandcamp.com"
    base_url = "https://bandcamp.com"
    status = "planned"
    description = "Independent paid/name-your-price store — kept for future reference."


class MusopenScraper(BaseMusicScraper):
    id = "musopen"
    name = "Musopen"
    domain = "musopen.org"
    base_url = "https://musopen.org"
    status = "planned"
    description = "Blocks automated HTTP requests (HTTP 403) — kept for future reference."
