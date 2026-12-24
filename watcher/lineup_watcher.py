#!/usr/bin/env python3
"""External 2-node HA watcher for Closura/lineup.

Runs outside GitHub Actions (active-active across two independent HA nodes with
staggered poll offsets). Reads its watch configuration directly from `config/sources.yaml`
on `Closura/lineup@master` using HTTP ETag caching, polls model/benchmark/YouTube feeds
every ~90 seconds, and fires a deduplicated `workflow_dispatch` event on any real change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

USER_AGENT = "closura-lineup-watcher/0.1 (+https://github.com/Closura/lineup)"
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"


def resolve_github_token() -> Optional[str]:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("LINEUP_GITHUB_TOKEN")
    if tok:
        return tok.strip()
    try:
        res = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:  # noqa: BLE001
        pass
    return None


def _is_github_https_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in {"api.github.com", "raw.githubusercontent.com"}


def http_get_conditional(
    url: str,
    *,
    etag: Optional[str] = None,
    last_modified: Optional[str] = None,
    token: Optional[str] = None,
    timeout: float = 20.0,
) -> Tuple[int, Optional[bytes], Optional[str], Optional[str]]:
    headers = {"User-Agent": USER_AGENT}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    if token and _is_github_https_url(url):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return (
                resp.status,
                resp.read(),
                resp.headers.get("ETag"),
                resp.headers.get("Last-Modified"),
            )
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return 304, None, etag, last_modified
        raise


def extract_source_signature(kind: str, body: bytes) -> str:
    """Compute a stable semantic fingerprint (ignoring noisy timestamps/headers)."""
    if kind == "github_branch_head":
        data = json.loads(body.decode("utf-8"))
        return str(data.get("sha") or hashlib.sha256(body).hexdigest())
    if kind == "json_model_ids":
        data = json.loads(body.decode("utf-8"))
        ids = sorted({m["id"] for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id")})
        return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()[:16] + f":n={len(ids)}"
    if kind == "youtube_rss":
        trimmed = body.lstrip()
        if trimmed.startswith(b"<?xml") or b"<feed" in trimmed[:400]:
            root = ET.fromstring(body)
            ns = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
            vids = [e.findtext("yt:videoId", default="", namespaces=ns) for e in root.findall("atom:entry", ns)[:10]]
            return hashlib.sha256(",".join(vids).encode("utf-8")).hexdigest()[:16]
        html_text = body.decode("utf-8", errors="ignore")
        vids = []
        for vid in re.findall(r'"(?:contentId|videoId)":"([a-zA-Z0-9_-]{11})"', html_text):
            if vid not in vids:
                vids.append(vid)
            if len(vids) >= 10:
                break
        if vids:
            return hashlib.sha256(",".join(vids).encode("utf-8")).hexdigest()[:16]
    return hashlib.sha256(body).hexdigest()[:16]


def compute_change_fingerprint(changed_sources: Dict[str, str]) -> str:
    """Deterministic cross-node fingerprint so two HA nodes detecting the same event collapse cleanly."""
    canonical = json.dumps(changed_sources, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def load_watch_sources(
    sources_cfg: Dict[str, Any],
) -> Tuple[int, str, int, List[Dict[str, Any]]]:
    w = sources_cfg.get("watcher") or {}
    interval = int(w.get("poll_interval_seconds", 90))
    event_type = str(w.get("dispatch_event_type", "lineup_source_changed"))
    cooldown = int(w.get("cooldown_seconds", 180))

    targets: List[Dict[str, Any]] = []
    for tier_name, tier_data in (sources_cfg.get("tiers") or {}).items():
        # Candidate-tier sources may never trigger pipeline dispatches.
        if tier_name == "candidate":
            continue
        for bucket in ("quantitative", "qualitative"):
            for src in tier_data.get(bucket) or []:
                if src.get("triggers_dispatch"):
                    targets.append({**src, "_tier": tier_name, "_bucket": bucket})
    return interval, event_type, cooldown, targets


def send_workflow_dispatch(
    repo: str,
    branch: str,
    payload: Dict[str, Any],
    token: str,
    workflow: str = "update-lineup.yml",
    timeout: float = 20.0,
) -> int:
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches"
    inputs = {
        "trigger_reason": str(payload.get("trigger_reason", "watcher"))[:120],
        "change_fingerprint": str(payload.get("change_fingerprint", ""))[:64],
        "detected_by": str(payload.get("detected_by", ""))[:64],
    }
    body = json.dumps({"ref": branch, "inputs": inputs}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.status


def send_repository_dispatch(
    repo: str,
    event_type: str,
    payload: Dict[str, Any],
    token: str,
    timeout: float = 20.0,
) -> int:
    url = f"https://api.github.com/repos/{repo}/dispatches"
    body = json.dumps({"event_type": event_type, "client_payload": payload}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.status


def _github_api_json(
    url: str,
    token: str,
    *,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    timeout: float = 20.0,
) -> Dict[str, Any]:
    if not _is_github_https_url(url):
        raise ValueError(f"Refusing to send GitHub token to non-GitHub URL: {url}")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw.strip() else {}


def ensure_promotion_pr(
    repo: str,
    branch: str,
    accepted_branch: str,
    token: str,
    *,
    last_pr_head_sha: Optional[str] = None,
    dry_run: bool = False,
    timeout: float = 20.0,
) -> Tuple[Optional[str], Optional[int], str]:
    """Ensure a rolling `branch -> accepted_branch` PR is open whenever `branch` is ahead.

    Returns `(head_sha, pr_number, action)` where `action` is one of:
    `in_sync`, `unchanged`, `dry_run`, `created`, `updated`, `already_exists`.
    """
    owner = repo.split("/", 1)[0]
    cmp_url = f"https://api.github.com/repos/{repo}/compare/{accepted_branch}...{branch}"
    cmp_data = _github_api_json(cmp_url, token, timeout=timeout)
    ahead = int(cmp_data.get("ahead_by") or 0)
    if ahead <= 0:
        return None, None, "in_sync"

    commits = cmp_data.get("commits") or []
    head_sha = str((commits[-1].get("sha") if commits else "") or cmp_data.get("base_commit", {}).get("sha") or "")
    if head_sha and head_sha == last_pr_head_sha:
        return head_sha, None, "unchanged"

    if dry_run:
        return head_sha, None, "dry_run"

    snap_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        raw_url = f"https://raw.githubusercontent.com/{repo}/{branch}/profiles/lineup.json"
        status, raw_body, _, _ = http_get_conditional(raw_url, token=token, timeout=timeout)
        if status == 200 and raw_body:
            snap_date = str(json.loads(raw_body.decode("utf-8")).get("snapshot_date") or snap_date)
    except Exception:  # noqa: BLE001
        pass

    title = f"Promote lineup recommendations to {accepted_branch} ({snap_date})"
    body = (
        f"Automated promotion PR from **`{branch}`** (Auto-Recommended Live) -> **`{accepted_branch}`** (Verified Production Picks).\n\n"
        f"- **Snapshot date:** `{snap_date}`\n"
        f"- **Commits ahead of `{accepted_branch}`:** {ahead}\n"
        f"- **Head SHA:** `{head_sha[:12]}`\n\n"
        f"Review the diff in `profiles/` and `README.md` and merge when you want these picks live on `{accepted_branch}`.\n"
    )

    pulls_url = (
        f"https://api.github.com/repos/{repo}/pulls"
        f"?base={urllib.parse.quote(accepted_branch)}&head={urllib.parse.quote(f'{owner}:{branch}')}&state=open"
    )
    open_prs = _github_api_json(pulls_url, token, timeout=timeout)
    if isinstance(open_prs, list) and open_prs:
        pr_num = int(open_prs[0]["number"])
        _github_api_json(
            f"https://api.github.com/repos/{repo}/pulls/{pr_num}",
            token,
            method="PATCH",
            payload={"title": title, "body": body},
            timeout=timeout,
        )
        return head_sha, pr_num, "updated"

    try:
        created = _github_api_json(
            f"https://api.github.com/repos/{repo}/pulls",
            token,
            method="POST",
            payload={"title": title, "body": body, "head": branch, "base": accepted_branch},
            timeout=timeout,
        )
        return head_sha, int(created["number"]), "created"
    except urllib.error.HTTPError as exc:
        if exc.code == 422:
            # Sibling HA node opened the PR concurrently; treat as idempotent.
            return head_sha, None, "already_exists"
        raise


class LineupWatcher:
    def __init__(
        self,
        *,
        repo: str,
        branch: str,
        state_path: Path,
        token: Optional[str],
        accepted_branch: str = "accepted",
        local_sources_path: Optional[Path] = None,
        dry_run: bool = False,
        node_id: Optional[str] = None,
    ) -> None:
        self.repo = repo
        self.branch = branch
        self.accepted_branch = accepted_branch
        self.state_path = state_path
        self.token = token
        self.local_sources_path = local_sources_path
        self.dry_run = dry_run
        self.node_id = node_id or socket.gethostname()
        self.state: Dict[str, Any] = self._load_state()
        self._cached_sources_cfg: Optional[Dict[str, Any]] = None

    def _load_state(self) -> Dict[str, Any]:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return {"sources": {}, "config_etag": None, "last_dispatch_ts": 0, "last_fingerprint": None}

    def _save_state(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.state, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def refresh_config(self) -> Dict[str, Any]:
        if self.local_sources_path:
            self._cached_sources_cfg = yaml.safe_load(self.local_sources_path.read_text(encoding="utf-8"))
            return self._cached_sources_cfg

        url = f"https://raw.githubusercontent.com/{self.repo}/{self.branch}/config/sources.yaml"
        # Only send If-None-Match when an in-memory config copy is actually cached.
        etag_to_send = self.state.get("config_etag") if self._cached_sources_cfg is not None else None
        status, body, etag, _ = http_get_conditional(
            url, etag=etag_to_send, token=self.token
        )
        if status == 200 and body is not None:
            self._cached_sources_cfg = yaml.safe_load(body.decode("utf-8"))
            self.state["config_etag"] = etag
        elif self._cached_sources_cfg is None:
            raise RuntimeError(f"Failed to load config/sources.yaml from {url} (status={status})")
        return self._cached_sources_cfg

    def poll_once(self) -> Dict[str, Any]:
        cfg = self.refresh_config()
        interval, event_type, cooldown, targets = load_watch_sources(cfg)
        src_state = self.state.setdefault("sources", {})
        pending_updates: Dict[str, Dict[str, Any]] = {}
        changed: Dict[str, str] = {}
        first_run = len(src_state) == 0

        for src in targets:
            sid = src["id"]
            prev = src_state.get(sid) or {}
            try:
                status, body, etag, last_mod = http_get_conditional(
                    src["url"],
                    etag=prev.get("etag"),
                    last_modified=prev.get("last_modified"),
                    token=self.token if _is_github_https_url(src["url"]) else None,
                )
            except Exception as exc:  # noqa: BLE001
                # Fallback for YouTube Atom RSS 5xx: scrape channel videos HTML.
                if src.get("kind") == "youtube_rss":
                    cid = src.get("channel_id") or (
                        urllib.parse.parse_qs(urllib.parse.urlparse(src["url"]).query).get("channel_id") or [None]
                    )[0]
                    if cid:
                        try:
                            req = urllib.request.Request(
                                f"https://www.youtube.com/channel/{cid}/videos",
                                headers={"User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"},
                            )
                            with urllib.request.urlopen(req, timeout=20.0) as resp:  # noqa: S310
                                status, body, etag, last_mod = resp.status, resp.read(), None, None
                        except Exception as fb_exc:  # noqa: BLE001
                            print(f"[{self.node_id}] WARN poll failed for {sid} (+fallback): {fb_exc}", file=sys.stderr)
                            continue
                    else:
                        print(f"[{self.node_id}] WARN poll failed for {sid}: {exc}", file=sys.stderr)
                        continue
                else:
                    print(f"[{self.node_id}] WARN poll failed for {sid}: {exc}", file=sys.stderr)
                    continue

            if status == 304 or body is None:
                continue

            try:
                sig = extract_source_signature(src["kind"], body)
            except Exception as exc:  # noqa: BLE001
                print(f"[{self.node_id}] WARN signature parse failed for {sid}: {exc}", file=sys.stderr)
                continue

            old_sig = prev.get("signature")
            new_entry = {"etag": etag, "last_modified": last_mod, "signature": sig}
            if not first_run and old_sig is not None and sig != old_sig:
                changed[sid] = sig
                pending_updates[sid] = new_entry
            else:
                src_state[sid] = new_entry

        result: Dict[str, Any] = {
            "node": self.node_id,
            "interval_seconds": interval,
            "checked": len(targets),
            "first_run_primed": first_run,
            "changed": changed,
            "dispatched": False,
        }

        if changed:
            fp = compute_change_fingerprint(changed)
            now = time.time()
            within_cooldown = (now - float(self.state.get("last_dispatch_ts") or 0)) < cooldown
            if within_cooldown:
                # Defer advancing src_state for changed sources so the event fires once cooldown ends.
                result["deferred_by_cooldown"] = True
            else:
                if fp != self.state.get("last_fingerprint"):
                    payload = {
                        "change_fingerprint": fp,
                        "trigger_reason": ",".join(sorted(changed.keys())),
                        "changed_sources": changed,
                        "detected_by": self.node_id,
                    }
                    if self.dry_run:
                        print(f"[{self.node_id}] DRY-RUN dispatch {event_type}: {json.dumps(payload)}")
                    else:
                        if not self.token:
                            raise RuntimeError("GITHUB_TOKEN is required to dispatch workflow")
                        send_workflow_dispatch(self.repo, self.branch, payload, self.token)
                        print(f"[{self.node_id}] Dispatched update-lineup.yml on {self.branch} (fp={fp}, changed={list(changed.keys())})")
                    self.state["last_dispatch_ts"] = now
                    self.state["last_fingerprint"] = fp
                    result["dispatched"] = True
                    result["fingerprint"] = fp
                # Advance src_state only AFTER dispatch succeeds (or fingerprint was already dispatched).
                src_state.update(pending_updates)

        if self.token and self.accepted_branch and not self.local_sources_path:
            try:
                head_sha, pr_num, pr_action = ensure_promotion_pr(
                    self.repo,
                    self.branch,
                    self.accepted_branch,
                    self.token,
                    last_pr_head_sha=self.state.get("last_pr_head_sha"),
                    dry_run=self.dry_run,
                )
                result["promotion_pr_action"] = pr_action
                if pr_num is not None:
                    result["promotion_pr_number"] = pr_num
                if pr_action in {"created", "updated", "already_exists"} and head_sha:
                    self.state["last_pr_head_sha"] = head_sha
                    print(f"[{self.node_id}] Promotion PR {pr_action} ({self.branch} -> {self.accepted_branch}, pr={pr_num}, head={head_sha[:12]})")
                elif pr_action == "in_sync":
                    self.state["last_pr_head_sha"] = None
            except Exception as exc:  # noqa: BLE001
                print(f"[{self.node_id}] WARN promotion PR sync failed: {exc}", file=sys.stderr)

        self._save_state()
        return result


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Closura Lineup 2-node HA watcher")
    p.add_argument("--repo", default=os.environ.get("LINEUP_REPO", "Closura/lineup"))
    p.add_argument("--branch", default=os.environ.get("LINEUP_BRANCH", "master"))
    p.add_argument("--state", default=os.environ.get("LINEUP_WATCHER_STATE", str(Path.home() / ".local/state/closura-lineup-watcher/state.json")))
    p.add_argument("--local-sources", default=None, help="Optional local config/sources.yaml path (for testing)")
    p.add_argument("--jitter-offset", type=int, default=int(os.environ.get("LINEUP_JITTER_OFFSET", "0")), help="Startup offset in seconds (e.g. 0 on node-a, 45 on node-b)")
    p.add_argument("--once", action="store_true", help="Run one poll cycle and exit")
    p.add_argument("--dry-run", action="store_true", help="Log dispatch instead of calling GitHub API")
    args = p.parse_args(argv)

    token = resolve_github_token()
    watcher = LineupWatcher(
        repo=args.repo,
        branch=args.branch,
        state_path=Path(args.state),
        token=token,
        local_sources_path=Path(args.local_sources) if args.local_sources else None,
        dry_run=args.dry_run,
    )

    if args.jitter_offset > 0 and not args.once:
        time.sleep(args.jitter_offset)

    while True:
        try:
            res = watcher.poll_once()
        except Exception as exc:  # noqa: BLE001
            print(f"[{watcher.node_id}] ERROR poll cycle failed: {exc}", file=sys.stderr)
            if args.once:
                return 1
            time.sleep(30)
            continue
        if args.once:
            print(json.dumps(res, indent=2))
            return 0
        time.sleep(max(30, int(res["interval_seconds"])))


if __name__ == "__main__":
    raise SystemExit(main())
