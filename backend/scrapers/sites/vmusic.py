"""Scraper for vmusic.ir (foreign discographies, rock & soundtracks via HTML search)."""

from backend.scrapers.sites.worldofmusic import _HtmlLinkFollowScraper


class VMusicScraper(_HtmlLinkFollowScraper):
    id = "vmusic"
    name = "VMusic"
    domain = "vmusic.ir"
    base_url = "https://vmusic.ir"
    status = "active"
    description = "Direct HTML scraper for vmusic.ir (foreign discographies, rock & instrumental in 320 kbps)."
