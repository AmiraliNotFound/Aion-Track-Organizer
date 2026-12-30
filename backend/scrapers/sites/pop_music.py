"""Scraper for pop-music.ir (HTML search + concurrent single-post MP3 extraction)."""

from __future__ import annotations

import html as html_lib
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

import httpx

from backend.scrapers.base import (
    DEFAULT_HEADERS,
    MediaLinkExtractor,
    WordPressMusicScraper,
    clean_mp3_url,
    clean_persian_post_title,
    detect_quality,
    normalize_mp3_key,
    parse_artist_title_from_filename,
    score_track_relevance,
    strip_html_tags,
    track_matches_mode,
)


class PopMusicScraper(WordPressMusicScraper):
    id = "pop_music"
    name = "PopMusic"
    domain = "pop-music.ir"
    base_url = "https://pop-music.ir"
    status = "active"
    description = "Direct HTML scraper for pop-music.ir (Persian pop & remixes in 320/128 kbps)."

    def _scrape_post_url(self, client: httpx.Client, post_url: str, idx: int) -> Optional[Dict[str, Any]]:
        try:
            r = client.get(post_url, timeout=7.0)
            if r.status_code != 200:
                return None

            p = MediaLinkExtractor()
            p.feed(r.text)
            if not p.mp3_links:
                return None

            downloads_by_q: Dict[str, str] = {}
            for raw_u, link_text in p.mp3_links:
                clean_u = clean_mp3_url(raw_u)
                if "dl.pop-music.ir" not in clean_u.lower() and len(p.mp3_links) > 4:
                    continue
                q = detect_quality(clean_u, link_text)
                if q not in downloads_by_q:
                    downloads_by_q[q] = clean_u

            if not downloads_by_q:
                return None

            downloads = [{"quality": q, "label": f"MP3 {q} kbps", "url": u} for q, u in downloads_by_q.items()]
            downloads.sort(key=lambda d: int(d["quality"]) if d["quality"].isdigit() else 0, reverse=True)
            best = downloads[0]

            h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", r.text, flags=re.I | re.S)
            raw_title = strip_html_tags(h1_m.group(1)) if h1_m else ""
            artist_en, title_en = parse_artist_title_from_filename(best["url"])
            fa_artist, fa_title, fa_clean = clean_persian_post_title(raw_title)
            cover_url = html_lib.unescape(p.images[0]) if p.images else ""

            return {
                "id": f"pop_music-{idx}",
                "provider": self.id,
                "provider_name": self.name,
                "title": title_en or fa_title or fa_clean,
                "artist": artist_en or fa_artist or "Unknown Artist",
                "persian_title": fa_clean,
                "cover_url": cover_url,
                "page_url": post_url,
                "date": "",
                "is_remix": "remix" in best["url"].lower() or "ریمیکس" in raw_title,
                "from_collection": "",
                "downloads": downloads,
                "best_url": best["url"],
                "best_quality": best["quality"],
            }
        except Exception:
            return None

    def search(self, query: str, limit: int = 25, search_mode: str = "all") -> Dict[str, Any]:
        query = (query or "").strip()
        mode = (search_mode or "all").strip().lower()
        if mode not in ("artist", "title", "all"):
            mode = "all"
        if not query:
            return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": mode, "total": 0, "results": []}

        results: List[Dict[str, Any]] = []
        with self._build_client(timeout=8.0) as client:
            r = client.get(f"{self.base_url}/?s={urllib.parse.quote(query)}")
            if r.status_code != 200:
                return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": mode, "total": 0, "results": []}

            all_links = list(dict.fromkeys(re.findall(r'href="(https://pop-music\.ir/[^"]+)"', r.text)))
            post_links = [
                l for l in all_links
                if "دانلود-آهنگ" in urllib.parse.unquote(l)
                and not any(b in l for b in ["/category/", "/tag/", "/page/", "wp-content", "?s=", "#"])
            ][:6]

            with ThreadPoolExecutor(max_workers=6) as pool:
                futs = [pool.submit(self._scrape_post_url, client, u, i) for i, u in enumerate(post_links, 1)]
                for fut in as_completed(futs):
                    item = fut.result()
                    if item:
                        results.append(item)

        seen = set()
        deduped = []
        for s in results:
            k = normalize_mp3_key(s.get("best_url", ""))
            if k and k not in seen:
                seen.add(k)
                deduped.append(s)

        if mode in ("artist", "title"):
            deduped = [s for s in deduped if track_matches_mode(s, query, mode)]
        else:
            deduped = [s for s in deduped if score_track_relevance(s, query, "all") >= 20]

        deduped.sort(key=lambda s: score_track_relevance(s, query, mode), reverse=True)
        final_results = deduped[:limit]
        return {
            "provider": self.id,
            "provider_name": self.name,
            "query": query,
            "search_mode": mode,
            "total": len(final_results),
            "results": final_results,
        }
