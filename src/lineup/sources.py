"""Fetchers for quantitative snapshots and tiered qualitative feeds."""
from __future__ import annotations

import gzip
import html as html_lib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

USER_AGENT = "closura-lineup/0.1 (+https://github.com/Closura/lineup)"
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"


def strip_html(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def load_priors_snapshot(source: str, timeout: float = 30.0) -> Dict[str, Any]:
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            raw = resp.read()
        if source.endswith(".gz") or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        data = json.loads(raw.decode("utf-8"))
    else:
        p = Path(source)
        raw = p.read_bytes()
        if p.suffix == ".gz" or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        data = json.loads(raw.decode("utf-8"))
    return data["snapshot"] if isinstance(data, dict) and "snapshot" in data else data


def _extract_yt_channel_videos_from_html(html_text: str, max_videos: int = 30) -> List[Dict[str, str]]:
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html_text)
    if not m:
        return []
    data = json.loads(m.group(1))
    entries: List[Dict[str, str]] = []
    seen: set[str] = set()

    def walk(obj: Any) -> None:
        if len(entries) >= max_videos:
            return
        if isinstance(obj, dict):
            if "contentId" in obj and "metadata" in obj:
                vid = str(obj.get("contentId") or "")
                lm = (obj.get("metadata") or {}).get("lockupMetadataViewModel") or {}
                title = (lm.get("title") or {}).get("content") or ""
                if vid and len(vid) == 11 and title and vid not in seen:
                    seen.add(vid)
                    entries.append(
                        {
                            "id": vid,
                            "title": title,
                            "published_at": "",
                            "url": f"https://www.youtube.com/watch?v={vid}",
                        }
                    )
                    return
            elif "videoId" in obj and "title" in obj:
                vid = str(obj.get("videoId") or "")
                t = obj.get("title")
                title = (
                    t.get("simpleText") or "".join(r.get("text", "") for r in (t.get("runs") or []))
                    if isinstance(t, dict)
                    else str(t or "")
                )
                if vid and len(vid) == 11 and title and vid not in seen:
                    seen.add(vid)
                    entries.append(
                        {
                            "id": vid,
                            "title": title,
                            "published_at": "",
                            "url": f"https://www.youtube.com/watch?v={vid}",
                        }
                    )
                    return
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for x in obj:
                walk(x)

    walk(data)
    return entries


def fetch_youtube_rss(
    feed_url: str,
    *,
    channel_id: Optional[str] = None,
    timeout: float = 15.0,
) -> List[Dict[str, str]]:
    """Fetch recent YouTube channel videos via Atom RSS with automatic channel-HTML fallback."""
    try:
        req = urllib.request.Request(feed_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        ns = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
        entries: List[Dict[str, str]] = []
        for entry in root.findall("atom:entry", ns):
            vid = entry.findtext("yt:videoId", default="", namespaces=ns)
            title = entry.findtext("atom:title", default="", namespaces=ns)
            published = entry.findtext("atom:published", default="", namespaces=ns)
            link_el = entry.find("atom:link", ns)
            link = link_el.attrib.get("href", "") if link_el is not None else f"https://www.youtube.com/watch?v={vid}"
            entries.append({"id": vid, "title": title, "published_at": published, "url": link})
        if entries:
            return entries
    except Exception:  # noqa: BLE001
        pass

    cid = channel_id
    if not cid:
        parsed = urllib.parse.urlparse(feed_url)
        cid = (urllib.parse.parse_qs(parsed.query).get("channel_id") or [None])[0]
    if not cid:
        return []

    chan_url = f"https://www.youtube.com/channel/{cid}/videos"
    req = urllib.request.Request(
        chan_url,
        headers={"User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        html_text = resp.read().decode("utf-8", errors="ignore")
    return _extract_yt_channel_videos_from_html(html_text)


def fetch_youtube_video_details(video_id: str, timeout: float = 15.0) -> Dict[str, str]:
    """Fetch exact publishDate and shortDescription from a YouTube watch page."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        html_text = resp.read().decode("utf-8", errors="ignore")
    m = re.search(r"var ytInitialPlayerResponse = (\{.*?\});", html_text)
    if not m:
        return {"id": video_id, "url": url, "title": "", "published_at": "", "description": ""}
    pr = json.loads(m.group(1))
    vd = pr.get("videoDetails") or {}
    mf = (pr.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    return {
        "id": video_id,
        "url": url,
        "title": str(vd.get("title") or ""),
        "published_at": str(mf.get("publishDate") or mf.get("uploadDate") or ""),
        "description": str(vd.get("shortDescription") or ""),
    }


def fetch_atom_entries(feed_url: str, max_entries: int = 30, timeout: float = 15.0) -> List[Dict[str, str]]:
    """Fetch and parse an Atom XML feed (e.g., Simon Willison's Weblog)."""
    req = urllib.request.Request(feed_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        raw = resp.read()
    root = ET.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out: List[Dict[str, str]] = []
    for entry in root.findall("a:entry", ns)[:max_entries]:
        title = entry.findtext("a:title", default="", namespaces=ns)
        pub = entry.findtext("a:published", default="", namespaces=ns) or entry.findtext(
            "a:updated", default="", namespaces=ns
        )
        summary = entry.findtext("a:summary", default="", namespaces=ns) or entry.findtext(
            "a:content", default="", namespaces=ns
        )
        link = ""
        for lel in entry.findall("a:link", ns):
            if lel.attrib.get("rel", "alternate") == "alternate" and lel.attrib.get("href"):
                link = lel.attrib["href"]
                break
        out.append(
            {
                "title": strip_html(title),
                "published_at": pub[:10] if pub else "",
                "url": link,
                "text": strip_html(summary)[:2000],
            }
        )
    return out


def fetch_hn_mentions(
    query: str,
    *,
    min_points: int = 80,
    after_epoch: Optional[int] = None,
    before_epoch: Optional[int] = None,
    hits_per_page: int = 10,
    timeout: float = 15.0,
) -> List[Dict[str, Any]]:
    """Query HN Algolia API with optional point-in-time window for lossless backtests."""
    params: Dict[str, Any] = {
        "query": query,
        "tags": "story",
        "hitsPerPage": hits_per_page,
    }
    numeric_filters = [f"points>={min_points}"]
    if after_epoch is not None:
        numeric_filters.append(f"created_at_i>={after_epoch}")
    if before_epoch is not None:
        numeric_filters.append(f"created_at_i<={before_epoch}")
    params["numericFilters"] = ",".join(numeric_filters)
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        payload = json.loads(resp.read().decode("utf-8"))
    results: List[Dict[str, Any]] = []
    for h in payload.get("hits") or []:
        oid = str(h.get("objectID") or "")
        results.append(
            {
                "id": oid,
                "title": h.get("title") or "",
                "points": int(h.get("points") or 0),
                "num_comments": int(h.get("num_comments") or 0),
                "created_at": h.get("created_at") or "",
                "hn_url": f"https://news.ycombinator.com/item?id={oid}",
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={oid}",
            }
        )
    return results


def fetch_hn_story_comments(story_id: str, *, max_comments: int = 10, timeout: float = 15.0) -> List[str]:
    """Fetch top-level developer comments for an HN story via Algolia items API."""
    url = f"https://hn.algolia.com/api/v1/items/{urllib.parse.quote(story_id)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        item = json.loads(resp.read().decode("utf-8"))
    comments: List[str] = []
    for ch in item.get("children") or []:
        txt = strip_html(ch.get("text") or "")
        if len(txt) < 35:
            continue
        comments.append(txt[:420])
        if len(comments) >= max_comments:
            break
    return comments


def fetch_openrouter_model_ids(timeout: float = 20.0) -> List[str]:
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/models",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        payload = json.loads(resp.read().decode("utf-8"))
    return sorted({m["id"] for m in (payload.get("data") or []) if isinstance(m, dict) and m.get("id")})
