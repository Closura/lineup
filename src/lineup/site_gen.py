"""Build the static data bundle consumed by the Closura Lineup web explorer."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from lineup.readme_gen import ROLE_SUBTITLES
from lineup.schema import load_json, load_yaml


def _load_dossiers(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    ddir = repo_root / "dossiers"
    out: Dict[str, Dict[str, Any]] = {}
    if not ddir.exists():
        return out
    for p in sorted(ddir.glob("*.yaml")):
        data = load_yaml(p)
        mid = str(data.get("model_id") or p.stem)
        ev = list(data.get("evidence") or [])
        ev.sort(key=lambda x: str(x.get("published_at") or ""), reverse=True)
        out[mid] = {"model_id": mid, "evidence": ev}
    return out


def _load_latest_replay(repo_root: Path) -> Optional[Dict[str, Any]]:
    data_dir = repo_root / "data"
    if not data_dir.exists():
        return None
    files = sorted(data_dir.glob("replay-benchmark-*.json"))
    if not files:
        return None
    try:
        return load_json(files[-1])
    except Exception:
        return None


def _load_accepted_lineup(repo_root: Path) -> Optional[Dict[str, Any]]:
    """Read profiles/lineup.json from origin/accepted or local accepted branch if present."""
    for ref in ("origin/accepted", "accepted"):
        try:
            proc = subprocess.run(
                ["git", "show", f"{ref}:profiles/lineup.json"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                doc = json.loads(proc.stdout)
                if isinstance(doc, dict) and isinstance(doc.get("lenses"), dict):
                    doc["channel"] = "accepted"
                    return doc
        except Exception:
            continue
    return None


def compute_channel_diffs(
    master_lineup: Dict[str, Any],
    accepted_lineup: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not accepted_lineup:
        return []
    diffs: List[Dict[str, Any]] = []
    m_lenses = master_lineup.get("lenses") or {}
    a_lenses = accepted_lineup.get("lenses") or {}
    for lname in ("subs-standard", "unlimited", "fast", "api-payg", "free-tier"):
        m_roles = (m_lenses.get(lname) or {}).get("roles") or {}
        a_roles = (a_lenses.get(lname) or {}).get("roles") or {}
        for rname, m_rdata in m_roles.items():
            m_cands = m_rdata.get("candidates") or []
            a_cands = (a_roles.get(rname) or {}).get("candidates") or []
            m_top = (m_cands[0]["model_id"], m_cands[0]["effort"]) if m_cands else (None, None)
            a_top = (a_cands[0]["model_id"], a_cands[0]["effort"]) if a_cands else (None, None)
            if m_top != a_top:
                diffs.append(
                    {
                        "lens": lname,
                        "role": rname,
                        "master": {"model_id": m_top[0], "effort": m_top[1]},
                        "accepted": {"model_id": a_top[0], "effort": a_top[1]},
                    }
                )
    return diffs


def build_site_bundle(
    repo_root: Path,
    *,
    master_lineup: Optional[Dict[str, Any]] = None,
    accepted_lineup: Optional[Dict[str, Any]] = None,
    include_git_accepted: bool = True,
) -> Dict[str, Any]:
    if master_lineup is None:
        master_lineup = load_json(repo_root / "profiles/lineup.json")
    if accepted_lineup is None and include_git_accepted:
        accepted_lineup = _load_accepted_lineup(repo_root)

    roles_cfg = load_yaml(repo_root / "config/roles.yaml")
    lenses_cfg = load_yaml(repo_root / "config/lenses.yaml")
    sources_cfg = load_yaml(repo_root / "config/sources.yaml")
    overrides_cfg = load_yaml(repo_root / "config/overrides.yaml")
    fm_path = repo_root / "config/failure-modes.yaml"
    failure_modes_cfg = load_yaml(fm_path) if fm_path.exists() else {"version": 1, "failure_modes": []}
    dossiers = _load_dossiers(repo_root)
    replay = _load_latest_replay(repo_root)

    diffs = compute_channel_diffs(master_lineup, accepted_lineup)

    return {
        "schema": "closura.lineup.site-bundle.v1",
        "generated_at": master_lineup.get("generated_at"),
        "snapshot_date": master_lineup.get("snapshot_date"),
        "synthesis_mode": master_lineup.get("synthesis_mode"),
        "channels": {
            "master": master_lineup,
            "accepted": accepted_lineup,
        },
        "channel_diffs": diffs,
        "roles_meta": {
            "subtitles": ROLE_SUBTITLES,
            "global_gates": roles_cfg.get("global_gates") or {},
            "roles": roles_cfg.get("roles") or {},
        },
        "lenses_meta": lenses_cfg.get("lenses") or {},
        "sources": sources_cfg,
        "failure_modes": failure_modes_cfg.get("failure_modes") or [],
        "overrides": {
            "synthesis_mode": overrides_cfg.get("synthesis_mode") or {},
            "blacklist_patterns": overrides_cfg.get("blacklist_patterns") or [],
        },
        "dossiers": dossiers,
        "replay": replay,
    }


def write_site_bundle(
    repo_root: Path,
    *,
    master_lineup: Optional[Dict[str, Any]] = None,
    accepted_lineup: Optional[Dict[str, Any]] = None,
    include_git_accepted: bool = True,
) -> Dict[str, Any]:
    bundle = build_site_bundle(
        repo_root,
        master_lineup=master_lineup,
        accepted_lineup=accepted_lineup,
        include_git_accepted=include_git_accepted,
    )
    out_dir = repo_root / "site" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "lineup-bundle.json"
    js_path = out_dir / "bundle.js"

    # Preserve prior generated_at if semantic payload is identical (zero-churn CI).
    def _strip_ts(doc: Dict[str, Any]) -> Dict[str, Any]:
        out = {k: v for k, v in doc.items() if k != "generated_at"}
        ch = out.get("channels")
        if isinstance(ch, dict):
            out["channels"] = {
                cname: ({k: v for k, v in cval.items() if k != "generated_at"} if isinstance(cval, dict) else cval)
                for cname, cval in ch.items()
            }
        return out

    if json_path.exists():
        try:
            prev = json.loads(json_path.read_text(encoding="utf-8"))
            if _strip_ts(prev) == _strip_ts(bundle) and prev.get("generated_at"):
                bundle["generated_at"] = prev["generated_at"]
                prev_m = ((prev.get("channels") or {}).get("master") or {}).get("generated_at")
                if prev_m and isinstance((bundle.get("channels") or {}).get("master"), dict):
                    bundle["channels"]["master"] = dict(bundle["channels"]["master"])
                    bundle["channels"]["master"]["generated_at"] = prev_m
        except Exception:
            pass

    payload = json.dumps(bundle, indent=2, sort_keys=False) + "\n"
    json_path.write_text(payload, encoding="utf-8")

    # Compact JS shim enables opening site/index.html directly via file:// with zero CORS errors.
    compact = json.dumps(bundle, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    js_path.write_text(
        "// Auto-generated by `lineup build-site`. Do not edit manually.\n"
        f"window.__LINEUP_BUNDLE__ = {compact};\n",
        encoding="utf-8",
    )
    return bundle
