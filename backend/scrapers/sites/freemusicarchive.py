"""Scraper for freemusicarchive.org (Creative Commons & independent free MP3s)."""

from __future__ import annotations

import html as html_lib
import json
import re
import urllib.parse
from typing import Any, Dict, List

import httpx

from backend.scrapers.base import BaseMusicScraper, DEFAULT_HEADERS


class FreeMusicArchiveScraper(BaseMusicScraper):
    id = "freemusicarchive"
    name = "Free Music Archive"
    domain = "freemusicarchive.org"
    base_url = "https://freemusicarchive.org"
    status = "active"
    description = "Creative Commons & independent free MP3 archive."

    def search(self, query: str, limit: int = 15, search_mode: str = "all") -> Dict[str, Any]:
        query = (query or "").strip()
        if not query or re.search(r"[\u0600-\u06FF]", query):
            return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": search_mode, "total": 0, "results": []}

        results: List[Dict[str, Any]] = []
        with httpx.Client(headers=DEFAULT_HEADERS, follow_redirects=True, timeout=8.0, verify=False) as client:
            r = client.get(f"https://freemusicarchive.org/search?quicksearch={urllib.parse.quote(query)}")
            if r.status_code != 200:
                return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": search_mode, "total": 0, "results": []}

            raw_infos = re.findall(r"""data-track-info=(?:"([^"]+)"|'([^']+)')""", r.text)
            seen = set()
            for d1, d2 in raw_infos:
                raw_json = html_lib.unescape(d1 or d2)
                try:
                    info = json.loads(raw_json)
                except Exception:
                    continue
                dl_url = info.get("downloadUrl") or info.get("playbackUrl") or ""
                if not dl_url or dl_url in seen:
                    continue
                seen.add(dl_url)
                tid = info.get("id") or len(results) + 1
                title = (info.get("title") or "").strip()
                artist = (info.get("artistName") or "Unknown Artist").strip()
                if not title:
                    continue
                results.append({
                    "id": f"fma-{tid}",
                    "provider": self.id,
                    "provider_name": self.name,
                    "title": title,
                    "artist": artist,
                    "persian_title": "",
                    "cover_url": info.get("imageUrl") or "",
                    "page_url": info.get("url") or "https://freemusicarchive.org",
                    "date": "",
                    "is_remix": "remix" in title.lower(),
                    "from_collection": info.get("albumTitle") or "",
                    "downloads": [{"quality": "320", "label": "MP3", "url": dl_url}],
                    "best_url": dl_url,
                    "best_quality": "320",
                })
                if len(results) >= limit:
                    break

        return {
            "provider": self.id,
            "provider_name": self.name,
            "query": query,
            "search_mode": search_mode,
            "total": len(results),
            "results": results,
        }
