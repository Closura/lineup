"""Render clean, scannable markdown tables into README.md between marker comments."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

START_MARKER = "<!-- LINEUP:AUTOGEN:START -->"
END_MARKER = "<!-- LINEUP:AUTOGEN:END -->"

LENS_ORDER = ("subs-standard", "api-payg", "free-tier")


def _fmt_cost(cost_val: Optional[float]) -> str:
    if cost_val == 0:
        return "$0"
    if cost_val is None:
        return "n/a"
    if cost_val >= 100:
        return f"${cost_val / 100.0:.2f}"
    return f"{cost_val:.2f}c"


def _fmt_providers(provs: Dict[str, Any]) -> str:
    keys = sorted((provs or {}).keys())
    if not keys:
        return "-"
    if len(keys) <= 3:
        return ", ".join(keys)
    return f"{', '.join(keys[:3])} +{len(keys) - 3}"


def _render_lens_table(ldata: Dict[str, Any]) -> List[str]:
    lines: List[str] = [
        "| Role | #1 Pick | Effort | Score | Est. Cost | Time | Caution | Runner-Up | Providers |",
        "| :--- | :--- | :---: | ---: | ---: | ---: | :---: | :--- | :--- |",
    ]
    for rname, rdata in (ldata.get("roles") or {}).items():
        cands = rdata.get("candidates") or []
        if not cands:
            lines.append(f"| `@{rname}` | *(none eligible)* | - | - | - | - | - | - | - |")
            continue
        top = cands[0]
        alt = next(
            (c for c in cands[1:] if c["model_id"] != top["model_id"]),
            cands[1] if len(cands) > 1 else None,
        )
        second = f"`{alt['model_id']}` `{alt['effort']}`" if alt else "-"
        cost_str = _fmt_cost(top.get("effective_cents_per_turn"))
        mins = top.get("minutes_per_turn")
        time_str = f"{mins:.1f}m" if mins is not None else "-"
        flags = top.get("caution_flags") or []
        caution_str = f"{len(flags)} flags" if flags else "clean"
        provs = _fmt_providers(top.get("providers") or {})
        lines.append(
            f"| `@{rname}` | **`{top['model_id']}`** | `{top['effort']}` | "
            f"**{top['role_score']:.1f}** | {cost_str} | {time_str} | {caution_str} | {second} | {provs} |"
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
    meta_parts.append(f"Updated `{lineup['generated_at']}`")

    lines: List[str] = [
        f"> {' · '.join(meta_parts)}",
        "",
    ]

    # Primary lens shown cleanly inline so the README opens directly on actionable picks.
    primary = lenses.get("subs-standard")
    if primary:
        lines.append(f"### Standard Developer Subscriptions (`subs-standard`)")
        lines.append("")
        lines.extend(_render_lens_table(primary))
        lines.append("")

    # Secondary lenses tucked inside clean collapsible disclosures to avoid table walls.
    for lname in ("api-payg", "free-tier"):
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

    # Staging queue collapsible disclosure.
    lines.append("<details>")
    lines.append(
        f"<summary><strong>Staging Queue</strong> ({len(staging)} recent releases waiting on benchmark coverage or tool-error gates)</summary>"
    )
    lines.append("")
    if not staging:
        lines.append("*No unsorted frontier releases currently in staging.*")
    else:
        lines.append("| Model | Lab | Released | AA Score | Coverage | Status | Gate Notes |")
        lines.append("| :--- | :--- | :---: | ---: | ---: | :---: | :--- |")
        for s in staging[:12]:
            aa = f"{s['aa_score']:.1f}" if s.get("aa_score") is not None else "-"
            reasons = "; ".join(s.get("quarantine_reasons") or []) or "ready"
            lines.append(
                f"| `{s['model_id']}` | {s['lab']} | {s['release_date']} | {aa} | "
                f"{s['coverage_pct']:.0f}% | `{s['status']}` | {reasons} |"
            )
    lines.append("")
    lines.append("</details>")

    # Optional replay benchmark receipt summary.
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
        lines.append("| Synthesis Mode | F1 | Precision | Recall | TP | FP | TN | FN |")
        lines.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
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
                f"{st['recall']:.3f} | {st['tp']} | {st['fp']} | {st['tn']} | {st['fn']} |"
            )
        lines.append("")
        lines.append("</details>")

    lines.append("")
    return "\n".join(lines)


_SHORT_ROLE = {
    "advisor": "adv",
    "heavy": "hvy",
    "daily": "day",
    "small": "sml",
    "design": "dsn",
    "3d": "3d",
    "writing": "wrt",
    "review": "rev",
    "finance": "fin",
    "sre": "sre",
}

_FAMILY_BAR_COLORS = {
    "light": {
        "claude": "#c46d49",
        "openai": "#242422",
        "gemini": "#3370db",
        "deepseek": "#2b4bb5",
        "glm": "#8b6346",
        "kimi": "#5458b8",
        "grok": "#5c636e",
        "mistral": "#c97a28",
        "meta": "#19937a",
        "default": "#2f4fb0",
    },
    "dark": {
        "claude": "#e08c68",
        "openai": "#e8e6de",
        "gemini": "#6ca2f8",
        "deepseek": "#49c4d6",
        "glm": "#cfa07a",
        "kimi": "#9b95f2",
        "grok": "#a4adb9",
        "mistral": "#e69f4f",
        "meta": "#38c9ab",
        "default": "#9aabf5",
    },
}

_FAMILY_LABELS = {
    "claude": "Anthropic",
    "openai": "OpenAI",
    "gemini": "Google",
    "deepseek": "DeepSeek",
    "glm": "Zhipu",
    "kimi": "Moonshot",
    "grok": "xAI",
    "mistral": "Mistral",
    "meta": "Meta",
}


def render_header_svg(lineup: Dict[str, Any], theme: str) -> str:
    dark = theme == "dark"
    bg = "#0d0c0b" if dark else "#fbfbf9"
    border = "#35332e" if dark else "#dddbd4"
    divider = "#282723" if dark else "#eceae3"
    grid = "#262521" if dark else "#eceae3"
    ink = "#f1f0ea" if dark else "#1a1a1a"
    ink2 = "#c9c7be" if dark else "#40403c"
    muted = "#a3a198" if dark else "#5c5b54"
    accent = "#9aabf5" if dark else "#2f4fb0"
    palette = _FAMILY_BAR_COLORS["dark" if dark else "light"]

    primary = ((lineup.get("lenses") or {}).get("subs-standard") or {}).get("roles") or {}
    role_order = ("advisor", "heavy", "daily", "small", "design", "3d", "writing", "review", "finance", "sre")
    ordered_keys = sorted(
        primary.keys(),
        key=lambda r: role_order.index(r) if r in role_order else 99,
    )
    bars: List[tuple[str, float, str]] = []
    for rname in ordered_keys:
        rdata = primary[rname]
        cands = rdata.get("candidates") or []
        if not cands:
            continue
        top = cands[0]
        bars.append((rname, float(top.get("role_score") or 0.0), str(top.get("family") or "default")))
    bars = bars[:10]

    bar_nodes: List[str] = []
    seen_families: List[str] = []
    base_y = 152.0
    max_h = 78.0
    for idx, (rname, score, fam) in enumerate(bars):
        if fam not in seen_families and fam in _FAMILY_LABELS:
            seen_families.append(fam)
        x = 768 + idx * 39
        h = max(10.0, min(max_h, (score / 100.0) * max_h))
        y = base_y - h
        color = palette.get(fam, palette["default"])
        short = _SHORT_ROLE.get(rname, rname[:3])
        cx = x + 12
        bar_nodes.append(
            f'    <rect x="{x}" y="{y:.1f}" width="24" height="{h:.1f}" rx="2" fill="{color}"/>\n'
            f'    <text x="{cx}" y="{y - 6:.1f}" fill="{ink2}">{round(score)}</text>\n'
            f'    <text x="{cx}" y="168" fill="{muted}">{short}</text>'
        )

    legend_nodes: List[str] = []
    lx = 760
    for fam in seen_families[:4]:
        color = palette.get(fam, palette["default"])
        label = _FAMILY_LABELS[fam]
        legend_nodes.append(
            f'    <rect x="{lx}" y="182" width="9" height="9" rx="1" fill="{color}"/>\n'
            f'    <text x="{lx + 14}" y="190">{label}</text>'
        )
        lx += 24 + len(label) * 6 + 18

    snap_date = str(lineup.get("snapshot_date") or "")
    bars_svg = "\n".join(bar_nodes)
    legend_svg = "\n".join(legend_nodes)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 220" width="1200" height="220" role="img" aria-label="Closura Lineup">
  <rect width="1200" height="220" fill="{bg}" rx="4"/>
  <rect x="0.5" y="0.5" width="1199" height="219" fill="none" stroke="{border}" stroke-width="1" rx="4"/>

  <text x="48" y="54" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" letter-spacing="1.8" fill="{muted}">CLOSURA · INTENT-TO-MODEL PROFILE REGISTRY</text>
  <text x="48" y="122" font-family="Georgia, 'Times New Roman', serif" font-size="64" font-weight="400" letter-spacing="-1.5" fill="{ink}">l<tspan font-style="italic" fill="{accent}" dx="1">i</tspan><tspan dx="1.5">neup</tspan></text>
  <text x="48" y="158" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="15.5" fill="{ink2}">Which model, at what effort, on which provider, for each job.</text>
  <text x="48" y="186" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11.5" fill="{muted}">master (auto-recommended live)   /   accepted (verified production)   /   not a proxy router</text>

  <line x1="726" y1="34" x2="726" y2="188" stroke="{divider}" stroke-width="1"/>

  <text x="760" y="54" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10.5" letter-spacing="1.2" fill="{muted}">ROLE FRONTIER · SUBS-STANDARD · {snap_date}</text>

  <line x1="760" y1="84" x2="1152" y2="84" stroke="{grid}" stroke-width="1" stroke-dasharray="2 4"/>
  <line x1="760" y1="118" x2="1152" y2="118" stroke="{grid}" stroke-width="1" stroke-dasharray="2 4"/>
  <line x1="760" y1="152" x2="1152" y2="152" stroke="{ink}" stroke-width="1"/>

  <g font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="9.5" text-anchor="middle">
{bars_svg}
  </g>

  <g font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" fill="{muted}">
{legend_svg}
  </g>
</svg>
'''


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
        (assets_dir / "header-light.svg").write_text(render_header_svg(lineup, "light"), encoding="utf-8")
        (assets_dir / "header-dark.svg").write_text(render_header_svg(lineup, "dark"), encoding="utf-8")
