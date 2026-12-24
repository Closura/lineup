"""Fetchers for quantitative snapshots and tiered qualitative feeds."""
from __future__ import annotations

import gzip
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

USER_AGENT = "closura-lineup/0.1 (+https://github.com/Closura/lineup)"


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


def fetch_youtube_rss(feed_url: str, timeout: float = 15.0) -> List[Dict[str, str]]:
    """Parse public YouTube Atom feed (unauthenticated, zero quota)."""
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
        link = link_el.attrib.get("href", "") if link_el is not None else ""
        entries.append(
            {
                "id": vid,
                "title": title,
                "published_at": published,
                "url": link,
            }
        )
    return entries


def fetch_hn_mentions(
    query: str,
    *,
    min_points: int = 80,
    before_epoch: Optional[int] = None,
    hits_per_page: int = 10,
    timeout: float = 15.0,
) -> List[Dict[str, Any]]:
    """Query HN Algolia API with optional point-in-time cutoff (`before_epoch`) for lossless backtests."""
    params: Dict[str, Any] = {
        "query": query,
        "tags": "story",
        "hitsPerPage": hits_per_page,
    }
    numeric_filters = [f"points>={min_points}"]
    if before_epoch is not None:
        numeric_filters.append(f"created_at_i<={before_epoch}")
    params["numericFilters"] = ",".join(numeric_filters)
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        payload = json.loads(resp.read().decode("utf-8"))
    results: List[Dict[str, Any]] = []
    for h in payload.get("hits") or []:
        results.append(
            {
                "id": str(h.get("objectID") or ""),
                "title": h.get("title") or "",
                "points": int(h.get("points") or 0),
                "num_comments": int(h.get("num_comments") or 0),
                "created_at": h.get("created_at") or "",
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
            }
        )
    return results


def fetch_openrouter_model_ids(timeout: float = 20.0) -> List[str]:
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/models",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        payload = json.loads(resp.read().decode("utf-8"))
    return sorted({m["id"] for m in (payload.get("data") or []) if isinstance(m, dict) and m.get("id")})
