"""Scraper for archive.org (Internet Archive public audio library)."""

from __future__ import annotations

import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

import httpx

from backend.scrapers.base import BaseMusicScraper, DEFAULT_HEADERS


class InternetArchiveScraper(BaseMusicScraper):
    id = "archive_org"
    name = "Internet Archive"
    domain = "archive.org"
    base_url = "https://archive.org"
    status = "active"
    description = "Public audio library (live concerts, vintage & Creative Commons MP3s)."

    def search(self, query: str, limit: int = 15, search_mode: str = "all") -> Dict[str, Any]:
        query = (query or "").strip()
        if not query or re.search(r"[\u0600-\u06FF]", query):
            return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": search_mode, "total": 0, "results": []}

        safe_q = re.sub(r'["\\]', "", query)
        if search_mode == "artist":
            q_expr = f'mediatype:audio AND creator:("{safe_q}")'
        elif search_mode == "title":
            q_expr = f'mediatype:audio AND title:("{safe_q}")'
        else:
            q_expr = f'mediatype:audio AND (title:("{safe_q}") OR creator:("{safe_q}"))'

        results: List[Dict[str, Any]] = []
        with httpx.Client(headers=DEFAULT_HEADERS, follow_redirects=True, timeout=8.0, verify=False) as client:
            r = client.get(
                "https://archive.org/advancedsearch.php",
                params={
                    "q": q_expr,
                    "fl[]": ["identifier", "title", "creator", "date"],
                    "rows": min(6, limit),
                    "output": "json",
                },
            )
            if r.status_code != 200:
                return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": search_mode, "total": 0, "results": []}

            docs = (r.json().get("response") or {}).get("docs") or []

            def _fetch_item(doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
                ident = doc.get("identifier")
                if not ident:
                    return None
                try:
                    mr = client.get(f"https://archive.org/metadata/{ident}/files", timeout=6.0)
                    if mr.status_code != 200:
                        return None
                    files = mr.json().get("result") or []
                    mp3_files = [f for f in files if str(f.get("name", "")).lower().endswith(".mp3")]
                    if not mp3_files:
                        return None
                    mp3_files.sort(key=lambda f: int(f.get("bitrate") or 0) if str(f.get("bitrate") or "").isdigit() else 0, reverse=True)
                    best_f = mp3_files[0]
                    fname = best_f.get("name")
                    dl_url = f"https://archive.org/download/{ident}/{urllib.parse.quote(fname)}"
                    creator = doc.get("creator") or "Internet Archive"
                    if isinstance(creator, list):
                        creator = ", ".join(str(x) for x in creator[:2])
                    title = doc.get("title") or os.path.splitext(fname)[0]
                    if isinstance(title, list):
                        title = str(title[0])
                    q_val = str(best_f.get("bitrate") or "320")
                    if not q_val.isdigit():
                        q_val = "320"
                    return {
                        "id": f"archive-{ident}",
                        "provider": self.id,
                        "provider_name": self.name,
                        "title": str(title).strip(),
                        "artist": str(creator).strip(),
                        "persian_title": "",
                        "cover_url": f"https://archive.org/services/img/{ident}",
                        "page_url": f"https://archive.org/details/{ident}",
                        "date": str(doc.get("date") or "")[:10],
                        "is_remix": "remix" in str(title).lower(),
                        "from_collection": "",
                        "downloads": [{"quality": q_val, "label": f"MP3 {q_val} kbps", "url": dl_url}],
                        "best_url": dl_url,
                        "best_quality": q_val,
                    }
                except Exception:
                    return None

            with ThreadPoolExecutor(max_workers=6) as pool:
                for item in pool.map(_fetch_item, docs):
                    if item:
                        results.append(item)

        return {
            "provider": self.id,
            "provider_name": self.name,
            "query": query,
            "search_mode": search_mode,
            "total": len(results),
            "results": results[:limit],
        }
