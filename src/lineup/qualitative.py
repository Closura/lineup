"""Qualitative dossier ingestion from tiered sources (Theo, Simon Willison, HN Algolia).

Builds strictly timestamped, cited dossiers under `dossiers/<model_id>.yaml` so both live
compiles and point-in-time historical replay backtests can evaluate modes 3A, 3B, and 3C
against real primary qualitative signals without hindsight leakage.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import yaml

from lineup.replay import _select_historical_releases
from lineup.sources import (
    fetch_atom_entries,
    fetch_hn_mentions,
    fetch_hn_story_comments,
    fetch_youtube_rss,
    fetch_youtube_video_details,
)
from lineup.synthesis import default_openai_compat_llm

POSITIVE_HINTS = (
    "impressive",
    "amazing",
    "insanely good",
    "addicted",
    "best",
    "strong",
    "fast",
    "cheap",
    "love",
    "solid",
    "great",
    "upgrade",
    "clean",
    "reliable",
    "crushes",
    "favorite",
    "back on top",
)
NEGATIVE_HINTS = (
    "regression",
    "worse",
    "slow",
    "expensive",
    "overhyped",
    "slop",
    "hallucinat",
    "broken",
    "buggy",
    "flaky",
    "refusal",
    "censored",
    "disappointing",
    "lazy",
    "rate limit",
    "context cliff",
    "degrades",
    "stuck",
)
CAUTION_PATTERNS: List[Tuple[str, str]] = [
    ("high_latency", r"\b(very slow|too slow|latency|takes forever|sluggish)\b"),
    ("expensive", r"\b(too expensive|pricing|costly|burns tokens|pricey)\b"),
    ("tool_calling_flaky", r"\b(tool call|function call).{0,40}\b(bug|fail|broken|flaky|error)\b"),
    ("effort_regression", r"\b(regression|worse than|downgrade|dumber)\b"),
    ("context_cliff", r"\b(long context|context window).{0,40}\b(degrade|forget|cliff|worse)\b"),
    ("benchmark_hype_gap", r"\b(benchmax|benchmark.{0,25}hype|overhyped|doesn't match benchmark)\b"),
    ("refusals_or_slop", r"\b(refusal|sycophant|slop|verbose|over-?cautious)\b"),
]


def _model_search_terms(model_id: str, display_name: str) -> List[str]:
    terms: List[str] = []
    if display_name and len(display_name) >= 4:
        terms.append(display_name.strip())
    pretty = model_id.replace("-", " ").strip()
    if pretty and pretty.lower() not in {t.lower() for t in terms}:
        terms.append(pretty)
    # Strip trailing date suffixes like -2026-12-01 or -1214 for cleaner queries.
    stripped = re.sub(r"\b(20\d{2}|[01]\d[0-3]\d)\b", "", pretty).strip()
    stripped = re.sub(r"\s+", " ", stripped)
    if len(stripped) >= 5 and stripped.lower() not in {t.lower() for t in terms}:
        terms.append(stripped)
    return terms


SAFE_MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def _published_on_or_after_release(published_at: str, release_date: str) -> bool:
    """Reject articles/videos published before a model's launch window (release_date - 1d)."""
    if not release_date or len(release_date) < 10:
        return True
    if not published_at or len(published_at) < 10:
        return False
    try:
        pub_d = dt.date.fromisoformat(published_at[:10])
        rel_d = dt.date.fromisoformat(release_date[:10])
    except ValueError:
        return False
    return pub_d >= (rel_d - dt.timedelta(days=1))


def _matches_model_text(text: str, model_id: str, display_name: str) -> bool:
    hay = text.lower()
    for term in _model_search_terms(model_id, display_name):
        t = term.lower()
        if len(t) < 5:
            continue
        # Require exact token boundary (also avoiding matching e.g. "5.5" inside "5.51").
        if re.search(r"(?<![a-z0-9.])" + re.escape(t) + r"(?![a-z0-9.])", hay):
            return True
    # Strict version-aware codename patterns (never match versionless "opus" or "astra" across versions).
    codename_hits = {
        "gemini-4-neon": (r"\bneon\b", r"\b(gemini|antigravity|google|t3 code|model|coding)\b"),
        "claude-opus-5.5": (r"\bopus\s*5\.5\b", r"\b(claude|anthropic|opus)\b"),
        "claude-opus-5.6": (r"\bopus\s*5\.6\b", r"\b(claude|anthropic|opus)\b"),
        "gpt-6.3-astra": (r"\b(gpt[-\s]*6\.3|astra\s*6\.3|6\.3\s*astra)\b", r"\b(gpt|openai|codex|astra)\b"),
        "gpt-6.2-astra": (r"\b(gpt[-\s]*6\.2|astra\s*6\.2|6\.2\s*astra)\b", r"\b(gpt|openai|codex|astra)\b"),
        "grok-4.7": (r"\bgrok\s*4\.?7\b", r"\b(xai|model|coding|grok)\b"),
    }
    if model_id in codename_hits:
        p1, p2 = codename_hits[model_id]
        if re.search(p1, hay) and re.search(p2, hay):
            return True
    return False


def _heuristic_extract(title: str, text: str) -> Dict[str, Any]:
    blob = f"{title}\n{text}".lower()
    pos = sum(1 for w in POSITIVE_HINTS if w in blob)
    neg = sum(1 for w in NEGATIVE_HINTS if w in blob)
    if pos == 0 and neg == 0:
        sentiment = 0.0
    else:
        sentiment = round(max(-1.0, min(1.0, (pos - neg) / max(pos + neg, 3))), 2)
    flags = [flag for flag, pat in CAUTION_PATTERNS if re.search(pat, blob)]
    snippet = text.strip().replace("\n", " ")[:240]
    summary = f"{title}: {snippet}" if snippet else title
    return {
        "sentiment": sentiment,
        "summary": summary[:320],
        "caution_flags": flags[:4],
        "extractor": "heuristic",
    }


def _llm_extract(
    model_name: str,
    source_name: str,
    published_at: str,
    title: str,
    body_text: str,
    llm_caller: Callable[[str], str],
) -> Dict[str, Any]:
    prompt = json.dumps(
        {
            "task": "Extract factual sentiment and caution flags ONLY from the provided source text.",
            "rules": [
                "Do NOT use outside knowledge or later model releases.",
                "sentiment must be a float in [-1.0, 1.0] reflecting developer reception of this model in the text.",
                "caution_flags must be short snake_case tags from the text only (e.g. high_latency, expensive, tool_calling_flaky, effort_regression, context_cliff, benchmark_hype_gap, refusals_or_slop) or [].",
                "summary must be 1-2 concise factual sentences grounded strictly in the provided text.",
                'Return strict JSON: {"sentiment": 0.0, "summary": "...", "caution_flags": []}',
            ],
            "model": model_name,
            "source": source_name,
            "published_at": published_at,
            "title": title,
            "excerpt": body_text[:3200],
        },
        indent=2,
    )
    raw = llm_caller(prompt)
    parsed = json.loads(raw)
    sent = max(-1.0, min(1.0, float(parsed.get("sentiment", 0.0))))
    flags = [str(f).strip() for f in (parsed.get("caution_flags") or []) if str(f).strip()][:5]
    summary = str(parsed.get("summary") or title).strip()[:360]
    return {
        "sentiment": round(sent, 2),
        "summary": summary,
        "caution_flags": flags,
        "extractor": "llm",
    }


def _merge_dossier_file(path: Path, model_id: str, new_items: List[Dict[str, Any]]) -> Tuple[int, int]:
    """Merge new evidence items by URL, preserving curated/manual entries."""
    existing: Dict[str, Any] = {"model_id": model_id, "evidence": []}
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing = loaded
            existing.setdefault("model_id", model_id)
            existing.setdefault("evidence", [])

    by_url: Dict[str, Dict[str, Any]] = {}
    ordered_urls: List[str] = []
    for ev in existing.get("evidence") or []:
        u = str(ev.get("url") or f"{ev.get('source_id')}:{ev.get('published_at')}:{ev.get('title')}")
        by_url[u] = ev
        ordered_urls.append(u)

    added = 0
    for ev in new_items:
        u = str(ev.get("url") or "")
        if not u:
            continue
        if u not in by_url:
            by_url[u] = ev
            ordered_urls.append(u)
            added += 1
        else:
            # Never overwrite manual entries, and never downgrade an LLM-extracted entry with heuristic extraction.
            prev_ev = by_url[u]
            prev_ext = prev_ev.get("extractor")
            new_ext = ev.get("extractor")
            if prev_ev.get("manual"):
                continue
            if prev_ext == "llm" and new_ext != "llm":
                continue
            if prev_ext is None and new_ext == "heuristic":
                continue
            by_url[u] = ev

    merged = [by_url[u] for u in ordered_urls]
    merged.sort(key=lambda e: (str(e.get("published_at") or ""), str(e.get("source_id") or "")))
    out_doc = {"model_id": model_id, "evidence": merged}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# Auto-ingested cited qualitative dossier (manual entries with `manual: true` are preserved).\n"
        + yaml.safe_dump(out_doc, sort_keys=False, width=120),
        encoding="utf-8",
    )
    return added, len(merged)


def ingest_qualitative_dossiers(
    repo_root: Path,
    snapshot: Dict[str, Any],
    models_cfg: Dict[str, Any],
    sources_cfg: Dict[str, Any],
    *,
    limit: int = 25,
    curated_only: bool = False,
    use_llm: bool = False,
    include_theo: bool = True,
    include_simon: bool = True,
    include_hn: bool = True,
    max_hn_threads: int = 2,
    hn_min_points: int = 40,
    llm_caller: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """Ingest real point-in-time qualitative dossiers for curated + recent historical models."""
    ddir = repo_root / "dossiers"
    snap_models = {m["id"]: m for m in snapshot.get("models") or []}

    # Target set: curated models + top `limit` well-measured historical releases.
    targets: Dict[str, Dict[str, Any]] = {}
    for mid in (models_cfg.get("models") or {}):
        if mid in snap_models:
            targets[mid] = snap_models[mid]
    if not curated_only:
        for m in _select_historical_releases(snapshot, models_cfg, limit=limit, curated_only=False):
            targets[m["id"]] = m

    use_llm_effective = use_llm or bool(
        llm_caller or (os.environ.get("LINEUP_LLM_BASE_URL") and os.environ.get("LINEUP_LLM_MODEL"))
    )
    caller = llm_caller or (default_openai_compat_llm if use_llm_effective else None)

    def extract(model_name: str, src_name: str, pub: str, title: str, text: str) -> Dict[str, Any]:
        if caller is not None:
            try:
                return _llm_extract(model_name, src_name, pub, title, text, caller)
            except Exception as exc:  # noqa: BLE001
                print(f"WARN LLM extraction fallback for {model_name}/{src_name}: {exc}", file=sys.stderr)
        return _heuristic_extract(title, text)

    # 1. Fetch Theo (YouTube) recent videos once (accepted tier) and pre-enrich AI/model videos with description + publishDate.
    theo_videos: List[Dict[str, str]] = []
    theo_detail_cache: Dict[str, Dict[str, str]] = {}
    ai_title_re = re.compile(
        r"\b(opus|sonnet|haiku|fable|claude|neon|carbon|helium|hydrogen|gemini|astra|sol|gpt|codex|openai|grok|deepseek|kimi|qwen|minimax|mistral|glm|model|tier list|antigravity|benchmark|anthropic|google)\b",
        re.I,
    )
    if include_theo:
        for src in ((sources_cfg.get("tiers") or {}).get("accepted") or {}).get("qualitative") or []:
            if src.get("id") == "theo-t3gg":
                try:
                    theo_videos = fetch_youtube_rss(src["url"], channel_id=src.get("channel_id"))
                except Exception as exc:  # noqa: BLE001
                    print(f"WARN Theo fetch failed: {exc}", file=sys.stderr)
                break
        for v in theo_videos:
            if ai_title_re.search(v.get("title", "")):
                vid = v["id"]
                try:
                    theo_detail_cache[vid] = fetch_youtube_video_details(vid)
                except Exception:  # noqa: BLE001
                    theo_detail_cache[vid] = {
                        "published_at": v.get("published_at", ""),
                        "description": "",
                        "title": v.get("title", ""),
                        "url": v.get("url", ""),
                    }

    # 2. Fetch Simon Willison Atom entries once (provisional tier).
    simon_entries: List[Dict[str, str]] = []
    if include_simon:
        for src in ((sources_cfg.get("tiers") or {}).get("provisional") or {}).get("qualitative") or []:
            if src.get("id") == "simon-willison":
                try:
                    simon_entries = fetch_atom_entries(src["url"], max_entries=30)
                except Exception as exc:  # noqa: BLE001
                    print(f"WARN Simon Willison fetch failed: {exc}", file=sys.stderr)
                break

    stats = {
        "targets_scanned": len(targets),
        "dossiers_written": 0,
        "evidence_added": 0,
        "theo_hits": 0,
        "simon_hits": 0,
        "hn_hits": 0,
        "models_with_evidence": [],
    }

    for mid, m in sorted(targets.items(), key=lambda kv: str(kv[1].get("releaseDate") or ""), reverse=True):
        mname = str(m.get("name") or mid)
        rdate = str(m.get("releaseDate") or "")
        items: List[Dict[str, Any]] = []

        # Match Theo YouTube videos against title + enriched description (pre-sponsor).
        for v in theo_videos:
            vid = v["id"]
            det = theo_detail_cache.get(vid) or {}
            desc_raw = det.get("description") or ""
            desc_clean = re.split(r"thank you .{0,40}sponsor", desc_raw, flags=re.I)[0].strip()
            match_blob = f"{v.get('title', '')} {desc_clean[:500]}"
            if _matches_model_text(match_blob, mid, mname):
                if not det:
                    try:
                        det = fetch_youtube_video_details(vid)
                        theo_detail_cache[vid] = det
                    except Exception:  # noqa: BLE001
                        det = {"published_at": v.get("published_at", ""), "description": "", "title": v.get("title", ""), "url": v.get("url", "")}
                    desc_clean = re.split(r"thank you .{0,40}sponsor", det.get("description") or "", flags=re.I)[0].strip()
                pub = (det.get("published_at") or v.get("published_at") or "")[:10]
                if not _published_on_or_after_release(pub, rdate):
                    continue
                ext = extract(mname, "Theo (t3.gg)", pub, det.get("title") or v["title"], desc_clean)
                items.append(
                    {
                        "source_id": "theo-t3gg",
                        "tier": "accepted",
                        "published_at": pub,
                        "url": det.get("url") or v["url"],
                        "title": det.get("title") or v["title"],
                        "sentiment": ext["sentiment"],
                        "summary": ext["summary"],
                        "caution_flags": ext["caution_flags"],
                        "extractor": ext.get("extractor", "heuristic"),
                    }
                )
                stats["theo_hits"] += 1

        # Match Simon Willison entries (only on/after model release date).
        for e in simon_entries:
            if not _published_on_or_after_release(e.get("published_at", ""), rdate):
                continue
            if _matches_model_text(f"{e['title']} {e['text'][:400]}", mid, mname):
                ext = extract(mname, "Simon Willison", e["published_at"], e["title"], e["text"])
                items.append(
                    {
                        "source_id": "simon-willison",
                        "tier": "provisional",
                        "published_at": e["published_at"],
                        "url": e["url"],
                        "title": e["title"],
                        "sentiment": ext["sentiment"],
                        "summary": ext["summary"],
                        "caution_flags": ext["caution_flags"],
                        "extractor": ext.get("extractor", "heuristic"),
                    }
                )
                stats["simon_hits"] += 1

        # Query Hacker News Algolia within launch window [releaseDate - 3d, releaseDate + 21d].
        if include_hn and rdate and len(rdate) == 10:
            try:
                rd = dt.date.fromisoformat(rdate)
                after_ep = int(dt.datetime(rd.year, rd.month, rd.day, tzinfo=dt.timezone.utc).timestamp()) - 3 * 86400
                before_ep = int(dt.datetime(rd.year, rd.month, rd.day, tzinfo=dt.timezone.utc).timestamp()) + 21 * 86400
            except ValueError:
                after_ep = before_ep = None

            hn_found: List[Dict[str, Any]] = []
            seen_ids: set[str] = set()
            for q in _model_search_terms(mid, mname)[:2]:
                try:
                    hits = fetch_hn_mentions(
                        q,
                        min_points=hn_min_points,
                        after_epoch=after_ep,
                        before_epoch=before_ep,
                        hits_per_page=5,
                    )
                except Exception as exc:  # noqa: BLE001
                    print(f"WARN HN query failed for {mid} ({q}): {exc}", file=sys.stderr)
                    continue
                for h in hits:
                    if h["id"] not in seen_ids and _matches_model_text(h["title"], mid, mname):
                        seen_ids.add(h["id"])
                        hn_found.append(h)
                if len(hn_found) >= max_hn_threads:
                    break
                time.sleep(0.1)

            hn_found.sort(key=lambda h: h["points"], reverse=True)
            for h in hn_found[:max_hn_threads]:
                try:
                    comments = fetch_hn_story_comments(h["id"], max_comments=8)
                except Exception:  # noqa: BLE001
                    comments = []
                pub = str(h.get("created_at") or "")[:10]
                body = f"HN Points: {h['points']}, Comments: {h['num_comments']}\nTop developer comments:\n" + "\n---\n".join(comments)
                ext = extract(mname, "Hacker News", pub, h["title"], body)
                items.append(
                    {
                        "source_id": "hacker-news",
                        "tier": "provisional",
                        "published_at": pub,
                        "url": h["hn_url"],
                        "title": h["title"],
                        "points": h["points"],
                        "num_comments": h["num_comments"],
                        "sentiment": ext["sentiment"],
                        "summary": ext["summary"],
                        "caution_flags": ext["caution_flags"],
                        "extractor": ext.get("extractor", "heuristic"),
                    }
                )
                stats["hn_hits"] += 1

        if items:
            if not SAFE_MODEL_ID_RE.match(mid):
                print(f"WARN skipping unsafe model_id for dossier path: {mid!r}", file=sys.stderr)
                continue
            out_path = (ddir / f"{mid}.yaml").resolve()
            if not out_path.is_relative_to(ddir.resolve()):
                print(f"WARN blocked dossier path traversal: {mid!r}", file=sys.stderr)
                continue
            added, total = _merge_dossier_file(out_path, mid, items)
            stats["dossiers_written"] += 1
            stats["evidence_added"] += added
            stats["models_with_evidence"].append({"model_id": mid, "items": total})

    return stats
