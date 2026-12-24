"""Render Slopalytics-style light/dark SVG leaderboard tables and README sections."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

START_MARKER = "<!-- LINEUP:AUTOGEN:START -->"
END_MARKER = "<!-- LINEUP:AUTOGEN:END -->"

LENS_ORDER = ("subs-standard", "unlimited", "fast", "api-payg", "free-tier")
ROLE_ORDER = (
    "advisor",
    "heavy",
    "orchestrator",
    "daily",
    "small",
    "design",
    "3d",
    "writing",
    "review",
    "finance",
    "sre",
    "vision",
)

LAB_COLORS_LIGHT: Dict[str, str] = {
    "claude": "#c46d49",
    "anthropic": "#c46d49",
    "openai": "#1f1f1d",
    "gemini": "#2b67d4",
    "google": "#2b67d4",
    "meta": "#168f77",
    "deepseek": "#1b7f8c",
    "glm": "#8c6244",
    "zhipu": "#8c6244",
    "kimi": "#594fb5",
    "moonshot": "#594fb5",
    "mistral": "#c47622",
    "grok": "#57606b",
    "xai": "#57606b",
    "minimax": "#3d724f",
    "amazon": "#b86b14",
    "ant": "#1677ff",
    "baidu": "#2932e1",
}

LAB_COLORS_DARK: Dict[str, str] = {
    "claude": "#e38f6a",
    "anthropic": "#e38f6a",
    "openai": "#ebe9e1",
    "gemini": "#6ea4f9",
    "google": "#6ea4f9",
    "meta": "#38c9ab",
    "deepseek": "#49c4d6",
    "glm": "#cfa07a",
    "zhipu": "#cfa07a",
    "kimi": "#9c96f4",
    "moonshot": "#9c96f4",
    "mistral": "#e69f4f",
    "grok": "#a4adb9",
    "xai": "#a4adb9",
    "minimax": "#72b587",
    "amazon": "#f0a94c",
    "ant": "#5ba4ff",
    "baidu": "#7c89ff",
}


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _norm_lab(family_or_lab: str) -> str:
    s = str(family_or_lab or "").strip().lower()
    if "claude" in s or "anthropic" in s:
        return "claude"
    if "openai" in s or "gpt" in s:
        return "openai"
    if "gemini" in s or "google" in s:
        return "gemini"
    if "deepseek" in s:
        return "deepseek"
    if "meta" in s or "llama" in s or "muse" in s:
        return "meta"
    if "glm" in s or "zhipu" in s or "z.ai" in s or "z-ai" in s:
        return "glm"
    if "kimi" in s or "moonshot" in s:
        return "kimi"
    if "mistral" in s:
        return "mistral"
    if "grok" in s or "xai" in s:
        return "grok"
    if "minimax" in s:
        return "minimax"
    if "amazon" in s or "nova" in s or "ergo" in s:
        return "amazon"
    if "ant" in s or "ling" in s:
        return "ant"
    if "baidu" in s or "ernie" in s:
        return "baidu"
    return s or "default"


def _lab_color(family_or_lab: str, dark: bool) -> str:
    key = _norm_lab(family_or_lab)
    palette = LAB_COLORS_DARK if dark else LAB_COLORS_LIGHT
    return palette.get(key, "#98958b" if dark else "#626159")


def _lab_icon_svg(family_or_lab: str, x: float, y: float, size: float, color: str) -> str:
    """Return a crisp self-contained SVG group for an AI lab logo scaled to `size`."""
    key = _norm_lab(family_or_lab)
    sc = size / 16.0
    t = f"translate({x:.1f},{y:.1f}) scale({sc:.3f})"
    if key == "claude":
        # Anthropic / Claude angled A + slash
        inner = (
            f'<path fill="{color}" d="M5.1 2.2h2.0l3.7 11.6H8.8l-.8-2.7H4.2l-.8 2.7H1.5L5.1 2.2Z'
            f'M7.4 9.2L6.1 4.8 4.8 9.2h2.6ZM10.4 2.2h2.0l2.6 11.6h-2.0L10.4 2.2Z"/>'
        )
    elif key == "openai":
        # OpenAI hexagonal blossom / knot
        inner = (
            f'<g fill="none" stroke="{color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
            f'<circle cx="8" cy="8" r="5.5"/>'
            f'<path d="M8 2.5v5.5M12.76 5.25L8 8M12.76 10.75L8 8M8 13.5V8M3.24 10.75L8 8M3.24 5.25L8 8"/>'
            f'<circle cx="8" cy="8" r="2.0" fill="{color}" stroke="none"/>'
            f"</g>"
        )
    elif key == "gemini":
        # Google Gemini 4-point star
        inner = (
            f'<path fill="{color}" d="M8 1.1c.6 3.85 3.05 6.3 6.9 6.9-3.85.6-6.3 3.05-6.9 6.9'
            f'-.6-3.85-3.05-6.3-6.9-6.9 3.85-.6 6.3-3.05 6.9-6.9Z"/>'
        )
    elif key == "deepseek":
        # Stylized whale / wave curve
        inner = (
            f'<path fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
            f'd="M2.0 10.4c1.6-4.8 6.4-6.4 10.3-3.3 1.2 1.0 1.6 2.5.8 3.6-.9 1.2-3.0 1.5-5.3.9-2.2-.5-3.8.2-5.8-1.2Z"/>'
            f'<circle cx="10.4" cy="8.1" r="1.0" fill="{color}"/>'
        )
    elif key == "mistral":
        # Mistral iconic stepped M mosaic
        inner = (
            f'<g fill="{color}">'
            f'<rect x="1.8" y="2.8" width="2.4" height="2.4"/><rect x="11.8" y="2.8" width="2.4" height="2.4"/>'
            f'<rect x="1.8" y="5.6" width="4.8" height="2.4"/><rect x="9.4" y="5.6" width="4.8" height="2.4"/>'
            f'<rect x="1.8" y="8.4" width="12.4" height="2.2"/>'
            f'<rect x="1.8" y="11.0" width="2.4" height="2.4"/><rect x="6.8" y="11.0" width="2.4" height="2.4"/><rect x="11.8" y="11.0" width="2.4" height="2.4"/>'
            f"</g>"
        )
    elif key == "meta":
        # Meta infinity loop
        inner = (
            f'<path fill="none" stroke="{color}" stroke-width="1.65" stroke-linecap="round" '
            f'd="M2.0 9.6c0-2.6 1.5-4.4 3.1-4.4 1.4 0 2.6 1.8 2.9 3.2.3 1.4 1.5 3.2 2.9 3.2 1.6 0 3.1-1.8 3.1-4.4'
            f' 0-2.6-1.5-4.4-3.1-4.4-1.4 0-2.6 1.8-2.9 3.2-.3 1.4-1.5 3.2-2.9 3.2-1.6 0-3.1-1.8-3.1-4.4Z" transform="translate(0 1.2)"/>'
        )
    elif key == "grok":
        # xAI Grok slash + ring
        inner = (
            f'<circle cx="8" cy="8" r="5.3" fill="none" stroke="{color}" stroke-width="1.5"/>'
            f'<path stroke="{color}" stroke-width="1.8" stroke-linecap="round" d="M4.2 12.6L12.4 2.8"/>'
        )
    elif key == "glm":
        # Zhipu geometric Z prism
        inner = (
            f'<path fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
            f'd="M3.0 3.5h10.0L3.0 12.5h10.0"/>'
        )
    elif key == "kimi":
        # Moonshot crescent + star
        inner = (
            f'<path fill="{color}" d="M9.8 2.4a5.8 5.8 0 1 0 3.8 10.1 4.6 4.6 0 1 1-3.8-10.1Z"/>'
            f'<circle cx="12.2" cy="4.4" r="1.2" fill="{color}"/>'
        )
    elif key == "minimax":
        # MiniMax twin pulse bars
        inner = (
            f'<g fill="{color}">'
            f'<rect x="2.2" y="5.5" width="2.2" height="5.5" rx="1"/>'
            f'<rect x="5.4" y="3.0" width="2.2" height="10.0" rx="1"/>'
            f'<rect x="8.6" y="4.5" width="2.2" height="7.5" rx="1"/>'
            f'<rect x="11.8" y="6.2" width="2.2" height="4.2" rx="1"/>'
            f"</g>"
        )
    elif key == "amazon":
        # Amazon curved smile arrow
        inner = (
            f'<path fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" d="M2.5 9.8c3.3 2.5 7.7 2.5 11.0 0"/>'
            f'<path fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="M11.0 8.5l2.6 1.2-1.2 2.4"/>'
            f'<circle cx="8" cy="5.4" r="2.2" fill="{color}"/>'
        )
    else:
        mono = _esc((key or "AI")[:2].upper())
        inner = (
            f'<rect x="1.5" y="1.5" width="13" height="13" rx="3" fill="none" stroke="{color}" stroke-width="1.3"/>'
            f'<text x="8" y="10.8" text-anchor="middle" font-size="7.2" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-weight="600" fill="{color}">{mono}</text>'
        )
    return f'<g transform="{t}">{inner}</g>'


def _fmt_cost(cost_val: Optional[float]) -> str:
    if cost_val == 0:
        return "$0"
    if cost_val is None:
        return "n/a"
    if cost_val >= 100:
        return f"${cost_val / 100.0:.2f}"
    return f"{cost_val:.2f}c"


def _fmt_time(mins: Optional[float]) -> str:
    if mins is None:
        return "-"
    if mins < 1.0:
        return f"{round(mins * 60)}s"
    return f"{mins:.1f}m"


def _fmt_cost_time(cost_val: Optional[float], mins: Optional[float], lens_mode: str = "", tok_s: Optional[float] = None) -> str:
    if lens_mode == "speed_first":
        t = _fmt_time(mins)
        if tok_s is not None:
            return f"{t} · {tok_s:.0f} t/s"
        return t
    cost_str = _fmt_cost(cost_val)
    if mins is None:
        return cost_str
    return f"{cost_str} · {_fmt_time(mins)}"


def _pretty_model(model_id: str) -> str:
    s = str(model_id or "")
    for prefix, repl in (
        ("claude-", ""),
        ("gpt-", "GPT-"),
        ("gemini-", "Gemini "),
        ("deepseek-", "DeepSeek "),
        ("glm-", "GLM "),
        ("kimi-", "Kimi "),
        ("grok-", "Grok "),
        ("mistral-", "Mistral "),
    ):
        if s.startswith(prefix):
            s = repl + s[len(prefix):]
            break
    s = s.replace("-1017", "").replace("-1214", "").replace("-", " ")
    # Preserve GPT-6.3 hyphenation and capitalize words cleanly
    s = s.replace("GPT ", "GPT-")
    parts = s.split(" ")
    out = []
    for p in parts:
        if not p:
            continue
        if p.startswith("GPT-") or p in ("GLM", "AI", "3D"):
            out.append(p)
        elif p[0].islower():
            out.append(p[0].upper() + p[1:])
        else:
            out.append(p)
    return " ".join(out)


def _short_model(model_id: str) -> str:
    return (
        model_id.replace("claude-", "")
        .replace("deepseek-", "ds-")
        .replace("-1017", "")
        .replace("-1214", "")
    )


def _ordered_roles(roles: Dict[str, Any]) -> List[str]:
    return sorted(roles.keys(), key=lambda r: ROLE_ORDER.index(r) if r in ROLE_ORDER else 99)


def render_lens_table_svg(
    lineup: Dict[str, Any],
    lens_name: str,
    theme: str,
) -> str:
    """Render a crisp, Slopalytics-inspired SVG leaderboard card for a single lens."""
    dark = theme == "dark"
    ldata = (lineup.get("lenses") or {}).get(lens_name) or {}
    lens_mode = str(ldata.get("mode") or "")
    roles = ldata.get("roles") or {}
    ordered = _ordered_roles(roles)

    bg = "#0d1117" if dark else "#ffffff"
    header_bg = "#141922" if dark else "#f7f6f1"
    row_alt = "#10151d" if dark else "#fbfbf9"
    border = "#28303d" if dark else "#e0ded5"
    row_line = "#1e2430" if dark else "#eceae2"
    ink = "#f0f6fc" if dark else "#171716"
    ink2 = "#c9d1d9" if dark else "#3c3c38"
    muted = "#8b949e" if dark else "#626159"
    track = "#1f2633" if dark else "#eae8e0"
    chip_bg = "#1b2230" if dark else "#f1efe8"
    chip_border = "#303a4b" if dark else "#dcd9ce"
    accent = "#95a8f7" if dark else "#2546a8"

    width = 896
    top_h = 54
    col_h = 30
    row_h = 40
    foot_h = 28
    height = top_h + col_h + row_h * max(len(ordered), 1) + foot_h

    font_sans = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
    font_mono = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

    label = str(ldata.get("label") or lens_name)
    snap_date = str(lineup.get("snapshot_date") or "")
    synth = str(lineup.get("synthesis_mode") or "3A")
    metric_hdr = "TIME / SPEED" if lens_mode == "speed_first" else "COST / TIME"

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{_esc(label)} lineup leaderboard">',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" fill="{bg}" stroke="{border}"/>',
        f'  <path d="M1 8a7 7 0 0 1 7-7h{width - 16}a7 7 0 0 1 7 7v{top_h - 8}H1V8Z" fill="{header_bg}"/>',
        f'  <line x1="1" y1="{top_h}" x2="{width - 1}" y2="{top_h}" stroke="{border}"/>',
        f'  <text x="20" y="25" font-family="{font_sans}" font-size="14" font-weight="700" fill="{ink}">{_esc(label)}</text>',
        f'  <text x="20" y="42" font-family="{font_mono}" font-size="10.5" fill="{muted}">lens: {_esc(lens_name)} · {len(ordered)} roles · synthesis {_esc(synth)}</text>',
        f'  <rect x="{width - 174}" y="15" width="154" height="24" rx="4" fill="{bg}" stroke="{border}"/>',
        f'  <circle cx="{width - 160}" cy="27" r="3.2" fill="#3fb950"/>',
        f'  <text x="{width - 150}" y="30.5" font-family="{font_mono}" font-size="10.5" fill="{ink2}">LIVE · {_esc(snap_date)}</text>',
    ]

    # Column headers
    cy = top_h + 20
    parts.extend(
        [
            f'  <text x="20" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">ROLE</text>',
            f'  <text x="140" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">#1 PICK</text>',
            f'  <text x="358" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">EFFORT</text>',
            f'  <text x="434" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">SCORE</text>',
            f'  <text x="670" y="{cy}" text-anchor="end" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">{metric_hdr}</text>',
            f'  <text x="694" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">RUNNER-UP</text>',
            f'  <line x1="1" y1="{top_h + col_h}" x2="{width - 1}" y2="{top_h + col_h}" stroke="{border}"/>',
        ]
    )

    for idx, rname in enumerate(ordered):
        y0 = top_h + col_h + idx * row_h
        ym = y0 + row_h / 2.0 + 4.0
        rdata = roles[rname]
        cands = rdata.get("candidates") or []

        if idx % 2 == 1:
            parts.append(f'  <rect x="1" y="{y0}" width="{width - 2}" height="{row_h}" fill="{row_alt}"/>')
        if idx > 0:
            parts.append(f'  <line x1="1" y1="{y0}" x2="{width - 1}" y2="{y0}" stroke="{row_line}"/>')

        if not cands:
            parts.append(f'  <text x="20" y="{ym:.1f}" font-family="{font_mono}" font-size="12" font-weight="600" fill="{accent}">@{_esc(rname)}</text>')
            parts.append(f'  <text x="140" y="{ym:.1f}" font-family="{font_sans}" font-size="12" font-style="italic" fill="{muted}">No eligible model in this lens</text>')
            continue

        top = cands[0]
        alt = next((c for c in cands[1:] if c["model_id"] != top["model_id"]), cands[1] if len(cands) > 1 else None)
        lcol = _lab_color(top.get("family", ""), dark)

        # Left lab color stripe
        parts.append(f'  <rect x="1" y="{y0 + 6}" width="3.5" height="{row_h - 12}" rx="1.5" fill="{lcol}"/>')
        # Role name
        parts.append(f'  <text x="20" y="{ym:.1f}" font-family="{font_mono}" font-size="12" font-weight="600" fill="{ink}">@{_esc(rname)}</text>')
        # #1 Lab logo + pretty model name
        parts.append("  " + _lab_icon_svg(top.get("family", ""), 140, y0 + 12, 16, lcol))
        pretty_top = _pretty_model(top["model_id"])
        parts.append(f'  <text x="163" y="{ym:.1f}" font-family="{font_sans}" font-size="12.5" font-weight="600" fill="{ink}">{_esc(pretty_top)}</text>')

        # Effort chip
        eff_txt = str(top["effort"])
        chip_w = max(46, len(eff_txt) * 7 + 16)
        parts.append(f'  <rect x="356" y="{y0 + 10}" width="{chip_w}" height="20" rx="4" fill="{chip_bg}" stroke="{chip_border}"/>')
        parts.append(f'  <text x="{356 + chip_w / 2:.1f}" y="{y0 + 23.5}" text-anchor="middle" font-family="{font_mono}" font-size="10.5" font-weight="500" fill="{ink2}">{_esc(eff_txt)}</text>')

        # Score bar + numeric score
        score_val = float(top["role_score"])
        bar_w = 88.0
        fill_w = max(4.0, min(bar_w, (score_val / 100.0) * bar_w))
        parts.append(f'  <rect x="434" y="{y0 + 16}" width="{bar_w:.0f}" height="8" rx="4" fill="{track}"/>')
        parts.append(f'  <rect x="434" y="{y0 + 16}" width="{fill_w:.1f}" height="8" rx="4" fill="{lcol}"/>')
        parts.append(f'  <text x="562" y="{ym:.1f}" text-anchor="end" font-family="{font_mono}" font-size="12.5" font-weight="700" fill="{ink}">{score_val:.1f}</text>')

        # Cost / Time (or Time / Speed on fast lens)
        ct_str = _fmt_cost_time(
            top.get("effective_cents_per_turn"),
            top.get("minutes_per_turn"),
            lens_mode=lens_mode,
            tok_s=top.get("output_tok_s"),
        )
        parts.append(f'  <text x="670" y="{ym:.1f}" text-anchor="end" font-family="{font_mono}" font-size="11.5" fill="{ink2}">{_esc(ct_str)}</text>')

        # Runner-up with mini lab icon
        if alt:
            acol = _lab_color(alt.get("family", ""), dark)
            parts.append("  " + _lab_icon_svg(alt.get("family", ""), 694, y0 + 13.5, 13, acol))
            alt_label = f"{_pretty_model(alt['model_id'])} · {alt['effort']}"
            if len(alt_label) > 26:
                alt_label = alt_label[:25] + "..."
            parts.append(f'  <text x="713" y="{ym:.1f}" font-family="{font_sans}" font-size="11.5" fill="{muted}">{_esc(alt_label)}</text>')
        else:
            parts.append(f'  <text x="694" y="{ym:.1f}" font-family="{font_mono}" font-size="11.5" fill="{muted}">-</text>')

    fy = top_h + col_h + row_h * max(len(ordered), 1)
    parts.extend(
        [
            f'  <line x1="1" y1="{fy}" x2="{width - 1}" y2="{fy}" stroke="{border}"/>',
            f'  <text x="20" y="{fy + 18}" font-family="{font_mono}" font-size="10" fill="{muted}">Closura/lineup · auto-generated from profiles/by-lens/{_esc(lens_name)}.json · interactive explorer in site/index.html</text>',
            "</svg>",
        ]
    )
    return "\n".join(parts) + "\n"


def render_staging_table_svg(lineup: Dict[str, Any], theme: str) -> str:
    """Render a crisp light/dark SVG card for the Staging Queue."""
    dark = theme == "dark"
    staging = (lineup.get("staging_candidates") or [])[:12]

    bg = "#0d1117" if dark else "#ffffff"
    header_bg = "#141922" if dark else "#f7f6f1"
    row_alt = "#10151d" if dark else "#fbfbf9"
    border = "#28303d" if dark else "#e0ded5"
    row_line = "#1e2430" if dark else "#eceae2"
    ink = "#f0f6fc" if dark else "#171716"
    ink2 = "#c9d1d9" if dark else "#3c3c38"
    muted = "#8b949e" if dark else "#626159"
    track = "#1f2633" if dark else "#eae8e0"
    warn_bg = "#2c2212" if dark else "#f7ebd7"
    warn_ink = "#e6b464" if dark else "#8c520d"
    good_bg = "#132918" if dark else "#e3f2e7"
    good_ink = "#78c888" if dark else "#1f6b33"

    width = 896
    top_h = 52
    col_h = 30
    row_h = 38
    foot_h = 26
    height = top_h + col_h + row_h * max(len(staging), 1) + foot_h
    font_sans = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
    font_mono = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Staging Queue">',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" fill="{bg}" stroke="{border}"/>',
        f'  <path d="M1 8a7 7 0 0 1 7-7h{width - 16}a7 7 0 0 1 7 7v{top_h - 8}H1V8Z" fill="{header_bg}"/>',
        f'  <line x1="1" y1="{top_h}" x2="{width - 1}" y2="{top_h}" stroke="{border}"/>',
        f'  <text x="20" y="24" font-family="{font_sans}" font-size="14" font-weight="700" fill="{ink}">Staging Queue (Day-0 Quarantine)</text>',
        f'  <text x="20" y="40" font-family="{font_mono}" font-size="10.5" fill="{muted}">{len(lineup.get("staging_candidates") or [])} recent launches held below 60% benchmark coverage or 1.5% tool-error gate</text>',
    ]

    cy = top_h + 20
    parts.extend(
        [
            f'  <text x="20" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">MODEL</text>',
            f'  <text x="278" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">LAB</text>',
            f'  <text x="382" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">COVERAGE (60% GATE)</text>',
            f'  <text x="536" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">STATUS</text>',
            f'  <text x="642" y="{cy}" font-family="{font_mono}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{muted}">GATE NOTES</text>',
            f'  <line x1="1" y1="{top_h + col_h}" x2="{width - 1}" y2="{top_h + col_h}" stroke="{border}"/>',
        ]
    )

    for idx, s in enumerate(staging):
        y0 = top_h + col_h + idx * row_h
        ym = y0 + row_h / 2.0 + 4.0
        if idx % 2 == 1:
            parts.append(f'  <rect x="1" y="{y0}" width="{width - 2}" height="{row_h}" fill="{row_alt}"/>')
        if idx > 0:
            parts.append(f'  <line x1="1" y1="{y0}" x2="{width - 1}" y2="{y0}" stroke="{row_line}"/>')

        lcol = _lab_color(s.get("lab") or s.get("model_id", ""), dark)
        parts.append("  " + _lab_icon_svg(s.get("lab") or s.get("model_id", ""), 20, y0 + 11, 16, lcol))
        display = str(s.get("name") or s["model_id"])
        if len(display) > 27:
            display = display[:26] + "..."
        parts.append(f'  <text x="43" y="{ym:.1f}" font-family="{font_sans}" font-size="12" font-weight="600" fill="{ink}">{_esc(display)}</text>')
        parts.append(f'  <text x="278" y="{ym:.1f}" font-family="{font_sans}" font-size="11.5" fill="{ink2}">{_esc(s.get("lab", "-"))}</text>')

        cov = float(s.get("coverage_pct") or 0.0)
        bar_w = 96.0
        fill_w = max(3.0, min(bar_w, (cov / 100.0) * bar_w))
        gate_x = 382.0 + 0.60 * bar_w
        parts.append(f'  <rect x="382" y="{y0 + 15}" width="{bar_w:.0f}" height="8" rx="4" fill="{track}"/>')
        parts.append(f'  <rect x="382" y="{y0 + 15}" width="{fill_w:.1f}" height="8" rx="4" fill="{good_ink if cov >= 60 else lcol}"/>')
        parts.append(f'  <line x1="{gate_x:.1f}" y1="{y0 + 12}" x2="{gate_x:.1f}" y2="{y0 + 26}" stroke="{muted}" stroke-dasharray="2 2"/>')
        parts.append(f'  <text x="514" y="{ym:.1f}" text-anchor="end" font-family="{font_mono}" font-size="11.5" font-weight="600" fill="{ink}">{cov:.0f}%</text>')

        is_ready = s.get("status") == "ready_for_sort"
        pill_bg = good_bg if is_ready else warn_bg
        pill_ink = good_ink if is_ready else warn_ink
        pill_txt = "ready" if is_ready else "quarantined"
        parts.append(f'  <rect x="536" y="{y0 + 9}" width="90" height="20" rx="4" fill="{pill_bg}"/>')
        parts.append(f'  <text x="581" y="{y0 + 22.5}" text-anchor="middle" font-family="{font_mono}" font-size="10.5" font-weight="600" fill="{pill_ink}">{pill_txt}</text>')

        raw_reasons = [
            r.replace("coverage ", "cov ").replace("tool_error unmeasured", "tool_err n/a").replace("tool_error ", "err ")
            for r in (s.get("quarantine_reasons") or [])
        ]
        reasons = "; ".join(raw_reasons) or "ready for curation"
        if len(reasons) > 34:
            reasons = reasons[:33] + "..."
        parts.append(f'  <text x="642" y="{ym:.1f}" font-family="{font_mono}" font-size="10.5" fill="{muted}">{_esc(reasons)}</text>')

    fy = top_h + col_h + row_h * max(len(staging), 1)
    parts.extend(
        [
            f'  <line x1="1" y1="{fy}" x2="{width - 1}" y2="{fy}" stroke="{border}"/>',
            f'  <text x="20" y="{fy + 16}" font-family="{font_mono}" font-size="10" fill="{muted}">Auto-staged from Priors snapshot ({_esc(lineup.get("snapshot_date", ""))}) · dashed line marks 60% coverage gate</text>',
            "</svg>",
        ]
    )
    return "\n".join(parts) + "\n"


def _picture_block(light_path: str, dark_path: str, alt: str) -> List[str]:
    return [
        "<p>",
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="{dark_path}" />',
        f'    <source media="(prefers-color-scheme: light)" srcset="{light_path}" />',
        f'    <img alt="{_esc(alt)}" src="{light_path}" width="100%" />',
        "  </picture>",
        "</p>",
    ]


def _render_lens_table(ldata: Dict[str, Any]) -> List[str]:
    lens_mode = str(ldata.get("mode") or "")
    metric_col = "Time / Speed" if lens_mode == "speed_first" else "Cost / Time"
    lines: List[str] = [
        f"| Role | #1 Pick | Effort | Score | {metric_col} | Runner-Up |",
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
        cost_time = _fmt_cost_time(
            top.get("effective_cents_per_turn"),
            top.get("minutes_per_turn"),
            lens_mode=lens_mode,
            tok_s=top.get("output_tok_s"),
        )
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
        f"{len(lenses)} lenses",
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
        lines.extend(
            _picture_block(
                "assets/table-subs-standard-light.svg",
                "assets/table-subs-standard-dark.svg",
                "Standard Developer Subscriptions Lineup Leaderboard",
            )
        )
        lines.append("")

    for lname in ("unlimited", "fast", "api-payg", "free-tier"):
        ldata = lenses.get(lname)
        if not ldata:
            continue
        lines.append("<details>")
        lines.append(f"<summary><strong>{ldata['label']}</strong> (<code>{lname}</code>)</summary>")
        lines.append("")
        lines.extend(
            _picture_block(
                f"assets/table-{lname}-light.svg",
                f"assets/table-{lname}-dark.svg",
                f"{ldata['label']} Lineup Leaderboard",
            )
        )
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
        lines.extend(
            _picture_block(
                "assets/table-staging-light.svg",
                "assets/table-staging-dark.svg",
                "Staging Queue Quarantine Table",
            )
        )
    lines.append("")
    lines.append("</details>")

    # Keep concise grounded interpretations for key flagship roles in subs-standard
    if primary:
        key_roles = [r for r in ("advisor", "heavy", "orchestrator", "design", "vision") if r in (primary.get("roles") or {})]
        interp_lines: List[str] = []
        for r in key_roles:
            interp = ((primary["roles"][r]).get("interpretation") or {})
            if interp.get("summary"):
                interp_lines.append(f"- **`@{r}`:** {interp['summary']} {interp.get('when_to_switch', '')}".strip())
        if interp_lines:
            lines.append("")
            lines.append("<details>")
            lines.append("<summary><strong>Grounded Role Interpretations</strong> (why #1 won, key catches, and when to switch)</summary>")
            lines.append("")
            lines.extend(interp_lines)
            lines.append("")
            lines.append("</details>")

    # Plaintext markdown fallback for copy-paste, grep, and screen readers
    lines.append("")
    lines.append("<details>")
    lines.append("<summary><strong>Plaintext Markdown Tables</strong> (copy-friendly fallback for all lenses)</summary>")
    lines.append("")
    for lname in LENS_ORDER:
        ldata = lenses.get(lname)
        if not ldata:
            continue
        lines.append(f"#### {ldata['label']} (`{lname}`)")
        lines.append("")
        lines.extend(_render_lens_table(ldata))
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
        for lname in (lineup.get("lenses") or {}):
            (assets_dir / f"table-{lname}-light.svg").write_text(
                render_lens_table_svg(lineup, lname, "light"), encoding="utf-8"
            )
            (assets_dir / f"table-{lname}-dark.svg").write_text(
                render_lens_table_svg(lineup, lname, "dark"), encoding="utf-8"
            )
        (assets_dir / "table-staging-light.svg").write_text(
            render_staging_table_svg(lineup, "light"), encoding="utf-8"
        )
        (assets_dir / "table-staging-dark.svg").write_text(
            render_staging_table_svg(lineup, "dark"), encoding="utf-8"
        )
