"""Scraper for worldofmusic.ir (foreign rock, progressive & indie albums via HTML search)."""

from __future__ import annotations

import html as html_lib
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

import httpx

from backend.scrapers.base import (
    MediaLinkExtractor,
    WordPressMusicScraper,
    clean_mp3_url,
    clean_persian_post_title,
    detect_quality,
    normalize_match_text,
    normalize_mp3_key,
    parse_artist_title_from_filename,
    score_track_relevance,
    strip_html_tags,
    track_matches_mode,
)


class _HtmlLinkFollowScraper(WordPressMusicScraper):
    """HTML search scraper for sites without WP-JSON that list post links on /?s=<query>."""

    def _scrape_post(self, client: httpx.Client, post_url: str, idx: int) -> List[Dict[str, Any]]:
        try:
            r = client.get(post_url, timeout=7.0)
            if r.status_code != 200:
                return []
            p = MediaLinkExtractor()
            p.feed(r.text)
            if not p.mp3_links:
                return []

            h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", r.text, flags=re.I | re.S)
            raw_title = strip_html_tags(h1_m.group(1)) if h1_m else ""
            fa_artist, fa_title, fa_clean = clean_persian_post_title(raw_title)
            cover_url = html_lib.unescape(p.images[0]) if p.images else ""

            grouped: Dict[str, List[tuple[str, str]]] = {}
            seen = set()
            for raw_u, txt in p.mp3_links:
                clean_u = clean_mp3_url(raw_u)
                uk = normalize_mp3_key(clean_u)
                if uk in seen:
                    continue
                seen.add(uk)
                a_en, t_en = parse_artist_title_from_filename(clean_u)
                tk = f"{normalize_match_text(a_en)}|{normalize_match_text(t_en)}" if t_en else uk
                grouped.setdefault(tk, []).append((clean_u, txt))

            out: List[Dict[str, Any]] = []
            for j, (_, links) in enumerate(grouped.items(), 1):
                by_q: Dict[str, str] = {}
                for cu, txt in links:
                    q = detect_quality(cu, txt)
                    if q not in by_q:
                        by_q[q] = cu
                dls = [{"quality": q, "label": f"MP3 {q} kbps", "url": u} for q, u in by_q.items()]
                dls.sort(key=lambda d: int(d["quality"]) if d["quality"].isdigit() else 0, reverse=True)
                best = dls[0]
                a_en, t_en = parse_artist_title_from_filename(best["url"])
                out.append({
                    "id": f"{self.id}-{idx}-{j}",
                    "provider": self.id,
                    "provider_name": self.name,
                    "title": t_en or fa_title or fa_clean,
                    "artist": a_en or fa_artist or "Unknown Artist",
                    "persian_title": fa_clean if len(grouped) == 1 else "",
                    "cover_url": cover_url,
                    "page_url": post_url,
                    "date": "",
                    "is_remix": "remix" in best["url"].lower() or "ریمیکس" in raw_title,
                    "from_collection": raw_title if len(grouped) > 1 else "",
                    "downloads": dls,
                    "best_url": best["url"],
                    "best_quality": best["quality"],
                })
            return out
        except Exception:
            return []

    def search(self, query: str, limit: int = 25, search_mode: str = "all") -> Dict[str, Any]:
        query = (query or "").strip()
        mode = (search_mode or "all").strip().lower()
        if mode not in ("artist", "title", "all"):
            mode = "all"
        if not query:
            return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": mode, "total": 0, "results": []}

        q_tokens = [t for t in normalize_match_text(query).split() if len(t) >= 3]
        results: List[Dict[str, Any]] = []
        with self._build_client(timeout=8.0) as client:
            r = client.get(f"{self.base_url}/?s={urllib.parse.quote(query)}")
            if r.status_code != 200:
                return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": mode, "total": 0, "results": []}

            host_pat = re.escape(self.domain)
            all_links = list(dict.fromkeys(re.findall(rf'href="(https?://(?:www\.)?{host_pat}/[^"]+)"', r.text, flags=re.I)))
            post_links = []
            for l in all_links:
                lu = urllib.parse.unquote(l).lower()
                if any(b in lu for b in ["/category/", "/tag/", "/page/", "wp-content", "?s=", "#", "/author/", "/feed"]):
                    continue
                if l.rstrip("/") == self.base_url.rstrip("/"):
                    continue
                if not q_tokens or any(t in normalize_match_text(lu) for t in q_tokens):
                    post_links.append(l)
                if len(post_links) >= 5:
                    break

            with ThreadPoolExecutor(max_workers=5) as pool:
                futs = [pool.submit(self._scrape_post, client, u, i) for i, u in enumerate(post_links, 1)]
                for fut in as_completed(futs):
                    results.extend(fut.result())

        if mode in ("artist", "title"):
            results = [s for s in results if track_matches_mode(s, query, mode)]
        else:
            results = [s for s in results if score_track_relevance(s, query, "all") >= 20]

        results.sort(key=lambda s: score_track_relevance(s, query, mode), reverse=True)
        return {
            "provider": self.id,
            "provider_name": self.name,
            "query": query,
            "search_mode": mode,
            "total": len(results[:limit]),
            "results": results[:limit],
        }


class WorldOfMusicScraper(_HtmlLinkFollowScraper):
    id = "worldofmusic"
    name = "WorldOfMusic"
    domain = "worldofmusic.ir"
    base_url = "https://worldofmusic.ir"
    status = "active"
    description = "Direct HTML scraper for worldofmusic.ir (foreign rock, progressive & indie in 320 kbps)."
