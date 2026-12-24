"""Render clean, zero-overflow markdown tables and transparent wordmarks into README.md."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

START_MARKER = "<!-- LINEUP:AUTOGEN:START -->"
END_MARKER = "<!-- LINEUP:AUTOGEN:END -->"

LENS_ORDER = ("subs-standard", "api-payg", "unlimited", "free-tier")
ROLE_ORDER = ("advisor", "heavy", "orchestrator", "daily", "small", "design", "3d", "writing", "review", "finance", "sre", "vision")


def _fmt_cost(cost_val: Optional[float]) -> str:
    if cost_val == 0:
        return "$0"
    if cost_val is None:
        return "n/a"
    if cost_val >= 100:
        return f"${cost_val / 100.0:.2f}"
    return f"{cost_val:.2f}c"


def _fmt_cost_time(cost_val: Optional[float], mins: Optional[float]) -> str:
    cost_str = _fmt_cost(cost_val)
    if mins is None:
        return cost_str
    return f"{cost_str} · {mins:.1f}m"


def _short_model(model_id: str) -> str:
    return (
        model_id.replace("claude-", "")
        .replace("deepseek-", "ds-")
        .replace("-1017", "")
    )


def _ordered_roles(roles: Dict[str, Any]) -> List[str]:
    return sorted(roles.keys(), key=lambda r: ROLE_ORDER.index(r) if r in ROLE_ORDER else 99)


def _render_lens_table(ldata: Dict[str, Any]) -> List[str]:
    lines: List[str] = [
        "| Role | #1 Pick | Effort | Score | Cost / Time | Runner-Up |",
        "| :--- | :--- | :---: | ---: | ---: | :--- |",
    ]
    roles = ldata.get("roles") or {}
    for rname in _ordered_roles(roles):
        rdata = roles[rname]
        cands = rdata.get("candidates") or []
        if not cands:
            lines.append(f"| `@{rname}` | *(none eligible)* | - | - | - | - |")
            continue
        top = cands[0]
        alt = next(
            (c for c in cands[1:] if c["model_id"] != top["model_id"]),
            cands[1] if len(cands) > 1 else None,
        )
        second = f"`{_short_model(alt['model_id'])}` `{alt['effort']}`" if alt else "-"
        cost_time = _fmt_cost_time(top.get("effective_cents_per_turn"), top.get("minutes_per_turn"))
        lines.append(
            f"| `@{rname}` | **`{top['model_id']}`** | `{top['effort']}` | "
            f"**{top['role_score']:.1f}** | {cost_time} | {second} |"
        )
    return lines


def _load_latest_replay(repo_root: Optional[Path]) -> Optional[Dict[str, Any]]:
    if not repo_root:
        return None
    data_dir = repo_root / "data"
    if not data_dir.exists():
        return None
    files = sorted(data_dir.glob("replay-benchmark-*.json"))
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None


def render_tables_markdown(lineup: Dict[str, Any], repo_root: Optional[Path] = None) -> str:
    lenses = lineup.get("lenses") or {}
    staging = lineup.get("staging_candidates") or []
    dossiers_count = 0
    if repo_root and (repo_root / "dossiers").exists():
        dossiers_count = len(list((repo_root / "dossiers").glob("*.yaml")))

    role_count = len((lenses.get("subs-standard") or {}).get("roles") or {})
    meta_parts = [
        f"Snapshot `{lineup['snapshot_date']}`",
        f"Channel `{lineup['channel']}`",
        f"Synthesis `{lineup['synthesis_mode']}`",
        f"{role_count} roles",
    ]
    if dossiers_count:
        meta_parts.append(f"{dossiers_count} dossiers")

    lines: List[str] = [
        f"> {' · '.join(meta_parts)}",
        "",
    ]

    primary = lenses.get("subs-standard")
    if primary:
        lines.append("### Standard Developer Subscriptions (`subs-standard`)")
        lines.append("")
        lines.extend(_render_lens_table(primary))
        lines.append("")

    for lname in ("unlimited", "api-payg", "free-tier"):
        ldata = lenses.get(lname)
        if not ldata:
            continue
        lines.append("<details>")
        lines.append(f"<summary><strong>{ldata['label']}</strong> (<code>{lname}</code>)</summary>")
        lines.append("")
        lines.extend(_render_lens_table(ldata))
        lines.append("")
        lines.append("</details>")
        lines.append("")

    lines.append("<details>")
    lines.append(
        f"<summary><strong>Staging Queue</strong> ({len(staging)} recent releases held below 60% coverage or tool-error gate)</summary>"
    )
    lines.append("")
    if not staging:
        lines.append("*No recent frontier releases currently quarantined in staging.*")
    else:
        lines.append("| Model | Lab | Coverage | Status | Gate Notes |")
        lines.append("| :--- | :--- | ---: | :---: | :--- |")
        for s in staging[:12]:
            reasons = "; ".join(s.get("quarantine_reasons") or []) or "ready"
            display = str(s.get("name") or s["model_id"])
            lines.append(
                f"| **{display}** | {s['lab']} | {s['coverage_pct']:.0f}% | `{s['status']}` | {reasons} |"
            )
    lines.append("")
    lines.append("</details>")

    replay = _load_latest_replay(repo_root)
    if replay and isinstance(replay.get("summary"), dict):
        lines.append("")
        lines.append("<details>")
        lines.append(
            f"<summary><strong>Historical Replay Scorecard</strong> "
            f"({replay.get('releases_tested', 0)} point-in-time releases, "
            f"{replay.get('releases_with_pit_dossiers', 0)} with cited dossiers, lens <code>{replay.get('lens', 'subs-standard')}</code>)</summary>"
        )
        lines.append("")
        lines.append("| Synthesis Mode | F1 | Precision | Recall | TP / FP | TN / FN |")
        lines.append("| :--- | ---: | ---: | ---: | :---: | :---: |")
        mode_labels = {
            "3A": "`3A` Deterministic + cited flags",
            "3B": "`3B` Bounded +/-3pt nudge + hysteresis",
            "3C": "`3C` Blind LLM synthesis",
        }
        for mkey in ("3A", "3B", "3C"):
            st = (replay.get("summary") or {}).get(mkey)
            if not st:
                continue
            lines.append(
                f"| {mode_labels.get(mkey, mkey)} | **{st['f1']:.3f}** | {st['precision']:.3f} | "
                f"{st['recall']:.3f} | {st['tp']} / {st['fp']} | {st['tn']} / {st['fn']} |"
            )
        lines.append("")
        lines.append("</details>")

    lines.append("")
    return "\n".join(lines)


def render_wordmark_svg(theme: str) -> str:
    """Render a clean, transparent-canvas editorial wordmark that blends natively into GitHub light/dark."""
    dark = theme == "dark"
    ink = "#f0f6fc" if dark else "#171716"
    accent = "#95a8f7" if dark else "#2546a8"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 92" width="360" height="92" role="img" aria-label="Closura Lineup">
  <text x="180" y="68" text-anchor="middle" font-family="Georgia, 'Times New Roman', serif" font-size="74" font-weight="400" letter-spacing="-2.2" fill="{ink}">l<tspan font-style="italic" fill="{accent}" dx="1">i</tspan><tspan dx="1.5">neup</tspan><tspan fill="{accent}">.</tspan></text>
</svg>
'''


# Kept as an alias for compatibility with older imports.
def render_header_svg(lineup: Dict[str, Any], theme: str) -> str:
    return render_wordmark_svg(theme)


def update_readme(readme_path: Path, lineup: Dict[str, Any]) -> None:
    content = readme_path.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        raise ValueError(f"{readme_path}: missing {START_MARKER} / {END_MARKER} markers")
    before, rest = content.split(START_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    block = render_tables_markdown(lineup, repo_root=readme_path.parent)
    updated = f"{before}{START_MARKER}\n{block}\n{END_MARKER}{after}"
    readme_path.write_text(updated, encoding="utf-8")
    assets_dir = readme_path.parent / "assets"
    if assets_dir.exists():
        (assets_dir / "wordmark-light.svg").write_text(render_wordmark_svg("light"), encoding="utf-8")
        (assets_dir / "wordmark-dark.svg").write_text(render_wordmark_svg("dark"), encoding="utf-8")
