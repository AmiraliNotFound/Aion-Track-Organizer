"""
Core base classes and HTML/URL parsing helpers shared across all website scrapers.
"""

from __future__ import annotations

import html as html_lib
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple

import httpx

from backend.apis import persian_to_english, strip_links_and_domains

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
}


def encode_media_url(url: str) -> str:
    """Safely percent-encode spaces/unicode in media URLs and Referer headers (guaranteed ASCII-safe)."""
    url = html_lib.unescape((url or "").strip())
    if not url:
        return ""
    parts = urllib.parse.urlsplit(url)
    netloc = parts.netloc
    try:
        netloc.encode("ascii")
    except UnicodeEncodeError:
        netloc = netloc.encode("idna").decode("ascii")
    path = urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/:@!$&'()*+,;=-._~[]")
    query = urllib.parse.quote(urllib.parse.unquote(parts.query), safe="=&/:@!$'()*+,;-._~?%")
    fragment = urllib.parse.quote(urllib.parse.unquote(parts.fragment), safe="")
    return urllib.parse.urlunsplit((parts.scheme, netloc, path, query, fragment))


def strip_html_tags(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<script[^>]*>.*?</script>", " ", raw, flags=re.I | re.S)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_match_text(text: str) -> str:
    """
    Normalize artist/title strings for resilient Persian-to-English spelling matching
    (e.g. 'Khoone' == 'Khune', 'Baroon' == 'Baron', 'Neshastom' == 'Neshestom').
    """
    if not text:
        return ""
    s = strip_links_and_domains(str(text))
    s = persian_to_english(s).lower()
    s = re.sub(r"[\(\[].*?[\)\]]", " ", s)
    s = re.sub(r"\b(?:feat|ft|featuring|remix|live|acoustic|version|320|128|kbps|mp3)\b", " ", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = s.replace("oo", "u").replace("ou", "u").replace("ee", "i").replace("aa", "a")
    s = re.sub(r"eh\b", "e", s)
    s = re.sub(r"(.)\1+", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def detect_quality(url: str, label: str = "") -> str:
    combined = f"{urllib.parse.unquote(url)} {label}".lower()
    if "320" in combined:
        return "320"
    if "128" in combined:
        return "128"
    if "256" in combined:
        return "256"
    if "192" in combined:
        return "192"
    return "320"


def parse_artist_title_from_filename(mp3_url: str) -> Tuple[str, str]:
    """Extract clean (artist, title) from a typical Persian music server MP3 filename."""
    path = urllib.parse.unquote(urllib.parse.urlsplit(mp3_url).path)
    stem = os.path.splitext(os.path.basename(path))[0]
    stem = strip_links_and_domains(stem)
    stem = re.sub(r"\s*[\(\[]?\s*(?:128|192|256|320)\s*(?:kbps)?\s*[\)\]]?", "", stem, flags=re.I)
    stem = re.sub(r"\(\s*Remix\s*-\s*\)", "(Remix)", stem, flags=re.I)
    stem = re.sub(r"^\d+[\.\-\s]+", "", stem)
    stem = stem.replace("_", " ")
    stem = re.sub(r"\s{2,}", " ", stem).strip(" -")

    if " - " in stem:
        artist, title = stem.split(" - ", 1)
        return artist.strip(), title.strip()
    if "-" in stem:
        parts = stem.split("-", 1)
        if len(parts[0].strip()) >= 2 and len(parts[1].strip()) >= 2:
            return parts[0].strip(), parts[1].strip()
    return "", stem


def clean_persian_post_title(raw_title: str) -> Tuple[str, str, str]:
    """Parse Persian post titles like 'دانلود آهنگ سوگند به نام دروغ' into (artist, title, clean)."""
    title = strip_html_tags(raw_title)
    cleaned = re.sub(
        r"^(?:دانلود\s+(?:آهنگ|ریمیکس(?:\s+آهنگ)?|موزیک|فول\s+آلبوم|گلچین(?:\s+معروف\s*ترین)?\s+آهنگ\s*های)\s+(?:جدید\s+)?)",
        "",
        title,
        flags=re.I,
    ).strip()

    if " به نام " in cleaned:
        artist, song = cleaned.split(" به نام ", 1)
        return artist.strip(), song.strip(), f"{artist.strip()} - {song.strip()}"
    if " از " in cleaned:
        song, artist = cleaned.split(" از ", 1)
        return artist.strip(), song.strip(), f"{artist.strip()} - {song.strip()}"
    if " - " in cleaned:
        artist, song = cleaned.split(" - ", 1)
        return artist.strip(), song.strip(), cleaned
    return "", cleaned or title, cleaned or title


class MediaLinkExtractor(HTMLParser):
    """Lightweight HTML parser extracting MP3 links (even with unencoded spaces) and cover images."""

    def __init__(self) -> None:
        super().__init__()
        self.mp3_links: List[Tuple[str, str]] = []
        self.images: List[str] = []
        self._in_a = False
        self._cur_href: Optional[str] = None
        self._cur_text: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()

        if t == "a":
            href = attr_map.get("href", "").strip()
            if ".mp3" in href.lower():
                self._in_a = True
                self._cur_href = href
                self._cur_text = []
        elif t in ("source", "audio"):
            src = attr_map.get("src", "").strip()
            if ".mp3" in src.lower():
                self.mp3_links.append((src, "audio"))
        elif t == "meta":
            prop = (attr_map.get("property") or attr_map.get("name") or "").lower()
            if prop in ("og:image", "twitter:image"):
                content = attr_map.get("content", "").strip()
                if content:
                    self.images.append(content)
        elif t == "img":
            src = (attr_map.get("src") or attr_map.get("data-src") or "").strip()
            if src and "wp-content/uploads" in src:
                self.images.append(src)

    def handle_data(self, data: str) -> None:
        if self._in_a:
            self._cur_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            if self._cur_href:
                self.mp3_links.append((self._cur_href, " ".join(self._cur_text).strip()))
            self._in_a = False
            self._cur_href = None
            self._cur_text = []


def extract_main_article_html(full_html: str) -> str:
    """Scope single-post extraction to <article> so sidebar/footer tracks don't pollute results."""
    m = re.search(r"<article\b[^>]*>.*?</article>", full_html, flags=re.I | re.S)
    if m:
        return m.group(0)
    m2 = re.search(r"<main\b[^>]*>.*?</main>", full_html, flags=re.I | re.S)
    if m2:
        return m2.group(0)
    return full_html


def normalize_mp3_key(url: str) -> str:
    parts = urllib.parse.urlsplit(html_lib.unescape(url.strip()))
    path = urllib.parse.unquote(parts.path).strip().lower()
    return f"{parts.netloc.lower()}{path}"


def clean_mp3_url(url: str) -> str:
    parts = urllib.parse.urlsplit(html_lib.unescape(url.strip()))
    if parts.query and re.fullmatch(r"_=\d+", parts.query):
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    return html_lib.unescape(url.strip())


def score_track_relevance(item: Dict[str, Any], query: str, search_mode: str = "all") -> int:
    """Score a scraped song entry against the user's query and search mode ('artist' | 'title' | 'all')."""
    q_raw = (query or "").lower().strip()
    q_norm = normalize_match_text(q_raw)
    q_tokens = [t for t in re.split(r"[\s\-_]+", q_raw) if len(t) >= 2]
    q_norm_tokens = [t for t in q_norm.split() if len(t) >= 2]

    artist_raw = (item.get("artist") or "").lower()
    title_raw = (item.get("title") or "").lower()
    persian_raw = (item.get("persian_title") or "").lower()
    url_raw = urllib.parse.unquote(item.get("best_url", "")).lower()

    artist_norm = normalize_match_text(artist_raw)
    title_norm = normalize_match_text(title_raw)
    persian_norm = normalize_match_text(persian_raw)

    def _field_matches(raw_field: str, norm_field: str) -> int:
        hits = sum(1 for tok in q_tokens if tok in raw_field)
        if hits == 0 and q_norm_tokens:
            hits = sum(1 for tok in q_norm_tokens if tok in norm_field)
        return hits

    artist_hits = _field_matches(f"{artist_raw} {persian_raw.split('-')[0] if '-' in persian_raw else ''}", artist_norm)
    title_hits = _field_matches(f"{title_raw} {persian_raw.split('-', 1)[1] if '-' in persian_raw else persian_raw}", title_norm)
    general_hits = _field_matches(f"{artist_raw} {title_raw} {persian_raw} {url_raw}", f"{artist_norm} {title_norm} {persian_norm}")

    score = 0
    if search_mode == "artist":
        score += artist_hits * 45 + general_hits * 8
        if q_norm and (artist_norm == q_norm or q_norm in artist_norm):
            score += 60
    elif search_mode == "title":
        score += title_hits * 45 + general_hits * 8
        if q_norm and (title_norm == q_norm or q_norm in title_norm):
            score += 60
    else:
        score += general_hits * 20
        if q_tokens and general_hits >= len(q_tokens):
            score += 30

    if not item.get("is_remix"):
        score += 10
    if item.get("best_quality") == "320":
        score += 5
    if not item.get("from_collection"):
        score += 3
    return score


def track_matches_mode(item: Dict[str, Any], query: str, search_mode: str) -> bool:
    if search_mode == "all":
        return True
    q_raw = (query or "").lower().strip()
    q_norm = normalize_match_text(q_raw)
    q_tokens = [t for t in re.split(r"[\s\-_]+", q_raw) if len(t) >= 2]
    q_norm_tokens = [t for t in q_norm.split() if len(t) >= 2]

    persian = (item.get("persian_title") or "").lower()
    if search_mode == "artist":
        target_raw = f"{(item.get('artist') or '').lower()} {persian.split('-')[0] if '-' in persian else persian}"
        target_norm = normalize_match_text(target_raw)
    else:
        target_raw = f"{(item.get('title') or '').lower()} {persian.split('-', 1)[1] if '-' in persian else persian}"
        target_norm = normalize_match_text(target_raw)

    if any(tok in target_raw for tok in q_tokens):
        return True
    if q_norm_tokens and any(tok in target_norm for tok in q_norm_tokens):
        return True
    return False


# =====================================================================
# BASE SCRAPER CLASSES
# =====================================================================

class BaseMusicScraper:
    id: str = ""
    name: str = ""
    domain: str = ""
    base_url: str = ""
    status: str = "planned"  # "active" | "planned"
    description: str = ""

    def search(self, query: str, limit: int = 25, search_mode: str = "all") -> Dict[str, Any]:
        raise NotImplementedError(f"Scraper '{self.id}' is not implemented yet.")

    def to_info(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "domain": self.domain,
            "base_url": self.base_url,
            "status": self.status,
            "description": self.description,
        }


class WordPressMusicScraper(BaseMusicScraper):
    """
    Reusable scraper for WordPress music sites whose search index is exposed at
    /wp-json/wp/v2/posts and whose download links live on single-post pages or
    inside multi-track compilation posts ('گلچین').
    """

    def _build_client(self, timeout: float = 9.0) -> httpx.Client:
        return httpx.Client(
            headers=DEFAULT_HEADERS,
            follow_redirects=True,
            timeout=timeout,
            verify=False,
            limits=httpx.Limits(max_connections=16, max_keepalive_connections=8),
        )

    def _search_wp_posts(self, client: httpx.Client, query: str, per_page: int = 8) -> List[Dict[str, Any]]:
        url = (
            f"{self.base_url}/wp-json/wp/v2/posts"
            f"?search={urllib.parse.quote(query)}&per_page={per_page}"
            f"&_fields=id,date,link,title,content,_links&_embed=wp:featuredmedia"
        )
        r = client.get(url)
        if r.status_code != 200:
            return []
        data = r.json()
        return data if isinstance(data, list) else []

    def _parse_compilation_content(
        self,
        post_id: int,
        post_title: str,
        post_url: str,
        post_date: str,
        cover_url: str,
        content_html: str,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        seen_keys = set()
        blocks = re.split(r"<hr\s*/?>", content_html, flags=re.I)
        if len(blocks) <= 1:
            blocks = [content_html]

        for block in blocks:
            parser = MediaLinkExtractor()
            parser.feed(block)
            if not parser.mp3_links:
                continue

            p_texts = [strip_html_tags(m) for m in re.findall(r"<p[^>]*>(.*?)</p>", block, flags=re.I | re.S)]
            label = ""
            for t in p_texts:
                if t and t not in ("دانلود", "پخش آنلاین") and "ملون موزیک" not in t and "گلچین" not in t and "لیست و دانلود" not in t:
                    label = t
                    break

            block_tracks: Dict[str, Dict[str, Any]] = {}
            for raw_url, link_text in parser.mp3_links:
                clean_u = clean_mp3_url(raw_url)
                key = normalize_mp3_key(clean_u)
                if key in seen_keys:
                    continue
                seen_keys.add(key)

                artist_en, title_en = parse_artist_title_from_filename(clean_u)
                quality = detect_quality(clean_u, link_text)
                group_key = f"{artist_en.lower()}|{title_en.lower()}" if title_en else key

                if group_key not in block_tracks:
                    fa_artist, fa_title = "", ""
                    if label and "-" in label:
                        parts = label.split("-", 1)
                        fa_artist, fa_title = parts[0].strip(), parts[1].strip()
                    elif label:
                        fa_title = label

                    block_tracks[group_key] = {
                        "id": f"{self.id}-{post_id}-{len(results)+1}",
                        "provider": self.id,
                        "provider_name": self.name,
                        "title": title_en or fa_title or post_title,
                        "artist": artist_en or fa_artist or "Unknown Artist",
                        "persian_title": label or post_title,
                        "cover_url": cover_url,
                        "page_url": post_url,
                        "date": post_date[:10] if post_date else "",
                        "is_remix": "remix" in clean_u.lower() or "ریمیکس" in (label + post_title),
                        "from_collection": strip_html_tags(post_title),
                        "downloads": [],
                    }

                existing_q = {d["quality"] for d in block_tracks[group_key]["downloads"]}
                if quality not in existing_q:
                    block_tracks[group_key]["downloads"].append({
                        "quality": quality,
                        "label": f"MP3 {quality} kbps",
                        "url": clean_u,
                    })

            for item in block_tracks.values():
                item["downloads"].sort(key=lambda d: int(d["quality"]) if d["quality"].isdigit() else 0, reverse=True)
                if item["downloads"]:
                    item["best_url"] = item["downloads"][0]["url"]
                    item["best_quality"] = item["downloads"][0]["quality"]
                    results.append(item)

        return results

    def _scrape_single_post(self, client: httpx.Client, post: Dict[str, Any]) -> List[Dict[str, Any]]:
        post_id = post.get("id", 0)
        raw_title = (post.get("title") or {}).get("rendered", "")
        post_url = post.get("link", "")
        post_date = post.get("date", "")
        content_html = (post.get("content") or {}).get("rendered", "")

        cover_url = ""
        embedded = post.get("_embedded") or {}
        fm = embedded.get("wp:featuredmedia") or []
        if fm and isinstance(fm[0], dict):
            cover_url = fm[0].get("source_url") or ""

        inline_parser = MediaLinkExtractor()
        inline_parser.feed(content_html)
        unique_inline_mp3s = {normalize_mp3_key(u) for u, _ in inline_parser.mp3_links}

        if len(unique_inline_mp3s) >= 2:
            return self._parse_compilation_content(post_id, raw_title, post_url, post_date, cover_url, content_html)

        downloads_by_q: Dict[str, str] = {}
        page_images: List[str] = []
        try:
            r = client.get(post_url)
            if r.status_code == 200:
                article_html = extract_main_article_html(r.text)
                p = MediaLinkExtractor()
                p.feed(article_html)
                page_images = p.images
                for raw_u, link_text in p.mp3_links:
                    clean_u = clean_mp3_url(raw_u)
                    q = detect_quality(clean_u, link_text)
                    if q not in downloads_by_q:
                        downloads_by_q[q] = clean_u

                if not downloads_by_q:
                    p_full = MediaLinkExtractor()
                    p_full.feed(r.text)
                    if not page_images:
                        page_images = p_full.images
                    slug_norm = normalize_match_text(urllib.parse.unquote(post_url))
                    for raw_u, link_text in p_full.mp3_links:
                        clean_u = clean_mp3_url(raw_u)
                        _, t_u = parse_artist_title_from_filename(clean_u)
                        t_norm = normalize_match_text(t_u)
                        if not t_norm or any(tok in slug_norm for tok in t_norm.split() if len(tok) >= 3) or len(p_full.mp3_links) <= 4:
                            q = detect_quality(clean_u, link_text)
                            if q not in downloads_by_q:
                                downloads_by_q[q] = clean_u

                if not downloads_by_q and inline_parser.mp3_links:
                    for raw_u, link_text in inline_parser.mp3_links:
                        clean_u = clean_mp3_url(raw_u)
                        q = detect_quality(clean_u, link_text)
                        if q not in downloads_by_q:
                            downloads_by_q[q] = clean_u
        except Exception:
            pass

        if not downloads_by_q:
            return []

        if not cover_url and page_images:
            cover_url = page_images[0]

        downloads = [{"quality": q, "label": f"MP3 {q} kbps", "url": u} for q, u in downloads_by_q.items()]
        downloads.sort(key=lambda d: int(d["quality"]) if d["quality"].isdigit() else 0, reverse=True)
        best = downloads[0]

        artist_en, title_en = parse_artist_title_from_filename(best["url"])
        fa_artist, fa_title, fa_clean = clean_persian_post_title(raw_title)

        m_eng = re.search(r"([A-Za-z0-9\s\'\-&]+?)\s+Song\s+By\s+([A-Za-z0-9\s\'\-&]+)", strip_html_tags(content_html))
        if m_eng:
            if not title_en:
                title_en = m_eng.group(1).strip()
            if not artist_en:
                artist_en = m_eng.group(2).strip()

        return [{
            "id": f"{self.id}-{post_id}",
            "provider": self.id,
            "provider_name": self.name,
            "title": title_en or fa_title or fa_clean,
            "artist": artist_en or fa_artist or "Unknown Artist",
            "persian_title": fa_clean,
            "cover_url": cover_url,
            "page_url": post_url,
            "date": post_date[:10] if post_date else "",
            "is_remix": "remix" in best["url"].lower() or "ریمیکس" in raw_title,
            "from_collection": "",
            "downloads": downloads,
            "best_url": best["url"],
            "best_quality": best["quality"],
        }]

    def search(self, query: str, limit: int = 30, search_mode: str = "all") -> Dict[str, Any]:
        query = (query or "").strip()
        mode = (search_mode or "all").strip().lower()
        if mode not in ("artist", "title", "all"):
            mode = "all"
        if not query:
            return {"provider": self.id, "query": query, "search_mode": mode, "results": [], "total": 0}

        with self._build_client() as client:
            posts = self._search_wp_posts(client, query, per_page=8)
            q_tokens = [t for t in re.split(r"[\s\-_]+", query.lower()) if len(t) >= 2]

            prioritized_posts = []
            for p in posts:
                title_plain = strip_html_tags((p.get("title") or {}).get("rendered", "")).lower()
                slug_plain = urllib.parse.unquote(p.get("link", "")).lower()
                content_plain = strip_html_tags((p.get("content") or {}).get("rendered", ""))[:500].lower()
                is_collection = ("گلچین" in title_plain or "فول آلبوم" in title_plain)
                if is_collection and mode == "artist" and not any(t in title_plain or t in slug_plain or t in content_plain for t in q_tokens):
                    continue
                prioritized_posts.append(p)

            all_songs: List[Dict[str, Any]] = []
            with ThreadPoolExecutor(max_workers=10) as pool:
                futures = [pool.submit(self._scrape_single_post, client, p) for p in prioritized_posts]
                for fut in as_completed(futures):
                    try:
                        all_songs.extend(fut.result())
                    except Exception:
                        pass

        deduped: Dict[str, Dict[str, Any]] = {}
        for song in all_songs:
            key = normalize_mp3_key(song.get("best_url", ""))
            if not key:
                continue
            if key not in deduped or len(song.get("downloads", [])) > len(deduped[key].get("downloads", [])):
                deduped[key] = song

        ranked = list(deduped.values())
        if mode in ("artist", "title"):
            ranked = [s for s in ranked if track_matches_mode(s, query, mode)]
        else:
            ranked = [s for s in ranked if score_track_relevance(s, query, "all") >= 20]

        ranked.sort(key=lambda s: score_track_relevance(s, query, mode), reverse=True)
        final_results = ranked[:limit]
        return {
            "provider": self.id,
            "provider_name": self.name,
            "query": query,
            "search_mode": mode,
            "total": len(final_results),
            "results": final_results,
        }


class WordPressInlineMusicScraper(WordPressMusicScraper):
    """
    Fast WordPress scraper for sites that embed direct MP3 links directly inside
    content.rendered (zero extra per-post HTTP fetches needed).
    """

    def _scrape_single_post(self, client: httpx.Client, post: Dict[str, Any]) -> List[Dict[str, Any]]:
        post_id = post.get("id", 0)
        raw_title = (post.get("title") or {}).get("rendered", "")
        post_url = post.get("link", "")
        post_date = post.get("date", "")
        content_html = (post.get("content") or {}).get("rendered", "")

        cover_url = ""
        embedded = post.get("_embedded") or {}
        fm = embedded.get("wp:featuredmedia") or []
        if fm and isinstance(fm[0], dict):
            cover_url = fm[0].get("source_url") or ""

        inline_parser = MediaLinkExtractor()
        inline_parser.feed(content_html)
        if not cover_url and inline_parser.images:
            cover_url = inline_parser.images[0]

        grouped: Dict[str, List[Tuple[str, str]]] = {}
        seen_urls = set()
        for raw_u, link_text in inline_parser.mp3_links:
            clean_u = clean_mp3_url(raw_u)
            ukey = normalize_mp3_key(clean_u)
            if ukey in seen_urls:
                continue
            seen_urls.add(ukey)
            a_en, t_en = parse_artist_title_from_filename(clean_u)
            tkey = f"{normalize_match_text(a_en)}|{normalize_match_text(t_en)}" if t_en else ukey
            grouped.setdefault(tkey, []).append((clean_u, link_text))

        if not grouped:
            return super()._scrape_single_post(client, post)

        is_album = len(grouped) >= 2
        fa_artist, fa_title, fa_clean = clean_persian_post_title(raw_title)
        results: List[Dict[str, Any]] = []

        for idx, (_, links) in enumerate(grouped.items(), 1):
            downloads_by_q: Dict[str, str] = {}
            for clean_u, link_text in links:
                q = detect_quality(clean_u, link_text)
                if q not in downloads_by_q:
                    downloads_by_q[q] = clean_u

            downloads = [{"quality": q, "label": f"MP3 {q} kbps", "url": u} for q, u in downloads_by_q.items()]
            downloads.sort(key=lambda d: int(d["quality"]) if d["quality"].isdigit() else 0, reverse=True)
            best = downloads[0]

            artist_en, title_en = parse_artist_title_from_filename(best["url"])
            results.append({
                "id": f"{self.id}-{post_id}-{idx}" if is_album else f"{self.id}-{post_id}",
                "provider": self.id,
                "provider_name": self.name,
                "title": title_en or fa_title or fa_clean,
                "artist": artist_en or fa_artist or "Unknown Artist",
                "persian_title": "" if is_album else fa_clean,
                "cover_url": cover_url,
                "page_url": post_url,
                "date": post_date[:10] if post_date else "",
                "is_remix": "remix" in best["url"].lower() or "ریمیکس" in raw_title,
                "from_collection": strip_html_tags(raw_title) if is_album else "",
                "downloads": downloads,
                "best_url": best["url"],
                "best_quality": best["quality"],
            })

        return results


class HtmlSearchCardScraper(WordPressMusicScraper):
    """
    Single-request HTML scraper for music sites whose /?s=<query> search page
    embeds each track's title, cover art, and direct MP3 link inside <article> cards.
    """

    def search(self, query: str, limit: int = 30, search_mode: str = "all") -> Dict[str, Any]:
        query = (query or "").strip()
        mode = (search_mode or "all").strip().lower()
        if mode not in ("artist", "title", "all"):
            mode = "all"
        if not query:
            return {"provider": self.id, "query": query, "search_mode": mode, "results": [], "total": 0}

        results: List[Dict[str, Any]] = []
        seen_urls = set()

        with self._build_client(timeout=10.0) as client:
            r = client.get(f"{self.base_url}/?s={urllib.parse.quote(query)}")
            if r.status_code != 200:
                return {"provider": self.id, "provider_name": self.name, "query": query, "search_mode": mode, "total": 0, "results": []}

            articles = re.findall(r"<article\b[^>]*>.*?</article>", r.text, flags=re.I | re.S)
            for idx, art in enumerate(articles, 1):
                parser = MediaLinkExtractor()
                parser.feed(art)
                if not parser.mp3_links:
                    continue

                title_m = re.search(r"<h[1-3][^>]*>(.*?)</h[1-3]>", art, flags=re.I | re.S)
                raw_title = strip_html_tags(title_m.group(1)) if title_m else ""
                link_m = re.search(r'href="(https?://' + re.escape(self.domain) + r'/[^"]+)"', art, flags=re.I)
                post_url = html_lib.unescape(link_m.group(1)) if link_m else self.base_url
                cover_url = html_lib.unescape(parser.images[0]) if parser.images else ""

                downloads_by_q: Dict[str, str] = {}
                for raw_u, link_text in parser.mp3_links:
                    clean_u = clean_mp3_url(raw_u)
                    if normalize_mp3_key(clean_u) in seen_urls:
                        continue
                    q = detect_quality(clean_u, link_text)
                    if q not in downloads_by_q:
                        downloads_by_q[q] = clean_u

                if not downloads_by_q:
                    continue

                downloads = [{"quality": q, "label": f"MP3 {q} kbps", "url": u} for q, u in downloads_by_q.items()]
                downloads.sort(key=lambda d: int(d["quality"]) if d["quality"].isdigit() else 0, reverse=True)
                best = downloads[0]
                seen_urls.add(normalize_mp3_key(best["url"]))

                artist_en, title_en = parse_artist_title_from_filename(best["url"])
                fa_artist, fa_title, fa_clean = clean_persian_post_title(raw_title)

                results.append({
                    "id": f"{self.id}-{idx}",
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
                })

        if mode in ("artist", "title"):
            results = [s for s in results if track_matches_mode(s, query, mode)]
        else:
            results = [s for s in results if score_track_relevance(s, query, "all") >= 20]

        results.sort(key=lambda s: score_track_relevance(s, query, mode), reverse=True)
        final_results = results[:limit]
        return {
            "provider": self.id,
            "provider_name": self.name,
            "query": query,
            "search_mode": mode,
            "total": len(final_results),
            "results": final_results,
        }
