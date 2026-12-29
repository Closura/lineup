"""Render Slopalytics & MyPriors inspired SVG leaderboard tables and README sections."""
from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

START_MARKER = "<!-- LINEUP:AUTOGEN:START -->"
END_MARKER = "<!-- LINEUP:AUTOGEN:END -->"

LENS_ORDER = ("subs-standard", "unlimited", "fast", "api-payg", "free-tier")
ROLE_SUBTITLES: Dict[str, str] = {
    "advisor": "Architecture & hard bugs",
    "heavy": "Multi-file engineering",
    "orchestrator": "Multi-agent delegation",
    "daily": "Everyday coding & Q&A",
    "small": "High-volume & triage",
    "lawyer": "Legal research & contracts",
    "physicist": "Physics & simulations",
    "mathematician": "Proofs & problem solving",
    "design": "Frontend UI & layout",
    "design-creative": "Art direction & concepts",
    "design-web": "HTML & React websites",
    "design-product": "Application interfaces",
    "design-reproduction": "Screenshot to code",
    "design-motion": "Code to video",
    "design-slides": "Presentation design",
    "design-vector": "SVG illustration",
    "3d": "WebGL, CAD & spatial",
    "writing": "Long-form editorial",
    "review": "Adversarial code audit",
    "finance": "Models & spreadsheets",
    "sre": "Infra, ops & security",
    "vision": "Screenshots, PDFs & QA",
}

LAB_DISPLAY: Dict[str, str] = {
    "claude": "Anthropic",
    "openai": "OpenAI",
    "gemini": "Google",
    "meta": "Meta",
    "deepseek": "DeepSeek",
    "glm": "Zhipu",
    "kimi": "Moonshot",
    "mistral": "Mistral",
    "grok": "xAI",
    "minimax": "MiniMax",
    "amazon": "Amazon",
    "ant": "Ant Group",
    "baidu": "Baidu",
}

# Slopalytics obsidian-native vivid model/lab colors (dark) and MyPriors crisp ink colors (light).
LAB_COLORS_LIGHT: Dict[str, str] = {
    "claude": "#c25d36",
    "anthropic": "#c25d36",
    "openai": "#161615",
    "gemini": "#2463eb",
    "google": "#2463eb",
    "gemini-helium": "#0d8a78",
    "meta": "#0c826d",
    "deepseek": "#1b6ec2",
    "glm": "#9a6024",
    "zhipu": "#9a6024",
    "kimi": "#5b4cc4",
    "moonshot": "#5b4cc4",
    "mistral": "#c96c16",
    "grok": "#4b5563",
    "xai": "#4b5563",
    "minimax": "#2e7d47",
    "amazon": "#b86b14",
    "ant": "#1677ff",
    "baidu": "#2932e1",
}

LAB_COLORS_DARK: Dict[str, str] = {
    "claude": "#e6916b",
    "anthropic": "#e6916b",
    "openai": "#f4f4f5",
    "gemini": "#60a5fa",
    "google": "#60a5fa",
    "gemini-helium": "#34d399",
    "meta": "#38c9ab",
    "deepseek": "#5cc4ff",
    "glm": "#dfa66b",
    "zhipu": "#dfa66b",
    "kimi": "#a69dfa",
    "moonshot": "#a69dfa",
    "mistral": "#f0a04b",
    "grok": "#b4bcc8",
    "xai": "#b4bcc8",
    "minimax": "#6fd18b",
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


def _model_color(family_or_lab: str, model_id: str, dark: bool) -> str:
    """Return vivid Slopalytics-inspired model color (distinguishing Neon green vs Helium teal)."""
    key = _norm_lab(family_or_lab)
    mid = str(model_id or "").lower()
    palette = LAB_COLORS_DARK if dark else LAB_COLORS_LIGHT
    if key == "gemini" and ("helium" in mid or "flash" in mid or "hydrogen" in mid):
        return palette["gemini-helium"]
    return palette.get(key, "#a1a1aa" if dark else "#52524c")


def _lab_color(family_or_lab: str, dark: bool) -> str:
    key = _norm_lab(family_or_lab)
    palette = LAB_COLORS_DARK if dark else LAB_COLORS_LIGHT
    return palette.get(key, "#a1a1aa" if dark else "#52524c")


def _lab_icon_svg(family_or_lab: str, x: float, y: float, size: float, color: str, *, dark: bool = True) -> str:
    """Return an authentic, self-contained vector AI lab mark scaled cleanly to `size`."""
    key = _norm_lab(family_or_lab)
    sc = size / 16.0
    t = f"translate({x:.1f},{y:.1f}) scale({sc:.3f})"
    if key == "claude":
        # Authentic Anthropic A\ geometric mark (crisp white on dark / ink on light, like Slopalytics)
        mark_c = "#f4f4f5" if dark else "#161615"
        inner = (
            f'<path fill="{mark_c}" d="M5.0 2.1h2.05l3.75 11.8H8.75l-.8-2.75H4.15l-.8 2.75H1.35L5.0 2.1Z'
            f'M7.35 9.25L6.05 4.75 4.75 9.25h2.6ZM10.45 2.1h2.05l2.65 11.8h-2.05L10.45 2.1Z"/>'
        )
    elif key == "openai":
        # Woven OpenAI blossom/knot
        mark_c = "#f4f4f5" if dark else "#161615"
        inner = (
            f'<g fill="none" stroke="{mark_c}" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="M8 2.1a2.7 2.7 0 0 1 2.55 1.85 2.7 2.7 0 0 1 3.05 1.4 2.7 2.7 0 0 1-.2 3.15 2.7 2.7 0 0 1-1.35 3.05 2.7 2.7 0 0 1-3.15.2A2.7 2.7 0 0 1 5.45 12.05a2.7 2.7 0 0 1-3.05-1.4 2.7 2.7 0 0 1 .2-3.15A2.7 2.7 0 0 1 3.95 4.45a2.7 2.7 0 0 1 3.15-.2A2.7 2.7 0 0 1 8 2.1Z"/>'
            f'<circle cx="8" cy="8" r="2.1"/>'
            f'<path d="M8 2.4v3.5M12.8 5.2L9.8 6.9M12.8 10.8L9.8 9.1M8 13.6v-3.5M3.2 10.8L6.2 9.1M3.2 5.2L6.2 6.9"/>'
            f"</g>"
        )
    elif key == "gemini":
        # Authentic 4-color Google G (blue, green, yellow, red) just like Slopalytics & MyPriors!
        inner = (
            '<path fill="#4285F4" d="M14.4 8.15c0-.46-.04-.92-.12-1.35H8v2.6h3.6a3.1 3.1 0 0 1-1.34 2.02v1.68h2.16c1.27-1.17 1.98-2.9 1.98-4.95Z"/>'
            '<path fill="#34A853" d="M8 14.65c1.8 0 3.31-.6 4.42-1.62l-2.16-1.68c-.6.4-1.36.64-2.26.64-1.74 0-3.22-1.17-3.75-2.75H2.02v1.73A6.65 6.65 0 0 0 8 14.65Z"/>'
            '<path fill="#FBBC05" d="M4.25 9.24a3.98 3.98 0 0 1 0-2.54V4.97H2.02a6.65 6.65 0 0 0 0 6.0l2.23-1.73Z"/>'
            '<path fill="#EA4335" d="M8 3.95c.98 0 1.86.34 2.55 1.0l1.91-1.91C11.3 1.97 9.8 1.3 8 1.3a6.65 6.65 0 0 0-5.98 3.67L4.25 6.7C4.78 5.12 6.26 3.95 8 3.95Z"/>'
        )
    elif key == "deepseek":
        inner = (
            f'<path fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
            f'd="M2.0 10.4c1.6-4.8 6.4-6.4 10.3-3.3 1.2 1.0 1.6 2.5.8 3.6-.9 1.2-3.0 1.5-5.3.9-2.2-.5-3.8.2-5.8-1.2Z"/>'
            f'<circle cx="10.4" cy="8.1" r="1.05" fill="{color}"/>'
        )
    elif key == "mistral":
        inner = (
            '<g>'
            '<rect x="1.8" y="2.8" width="2.4" height="2.4" fill="#facc15"/><rect x="11.8" y="2.8" width="2.4" height="2.4" fill="#facc15"/>'
            '<rect x="1.8" y="5.6" width="4.8" height="2.4" fill="#fb923c"/><rect x="9.4" y="5.6" width="4.8" height="2.4" fill="#fb923c"/>'
            '<rect x="1.8" y="8.4" width="12.4" height="2.2" fill="#f97316"/>'
            '<rect x="1.8" y="11.0" width="2.4" height="2.4" fill="#ea580c"/><rect x="6.8" y="11.0" width="2.4" height="2.4" fill="#ea580c"/><rect x="11.8" y="11.0" width="2.4" height="2.4" fill="#ea580c"/>'
            "</g>"
        )
    elif key == "meta":
        inner = (
            '<path fill="none" stroke="#1877f2" stroke-width="1.7" stroke-linecap="round" '
            'd="M2.0 9.6c0-2.6 1.5-4.4 3.1-4.4 1.4 0 2.6 1.8 2.9 3.2.3 1.4 1.5 3.2 2.9 3.2 1.6 0 3.1-1.8 3.1-4.4'
            ' 0-2.6-1.5-4.4-3.1-4.4-1.4 0-2.6 1.8-2.9 3.2-.3 1.4-1.5 3.2-2.9 3.2-1.6 0-3.1-1.8-3.1-4.4Z" transform="translate(0 1.2)"/>'
        )
    elif key == "grok":
        mark_c = "#f4f4f5" if dark else "#161615"
        inner = (
            f'<circle cx="8" cy="8" r="5.3" fill="none" stroke="{mark_c}" stroke-width="1.5"/>'
            f'<path stroke="{mark_c}" stroke-width="1.8" stroke-linecap="round" d="M4.2 12.6L12.4 2.8"/>'
        )
    elif key == "glm":
        inner = (
            f'<path fill="none" stroke="{color}" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round" '
            f'd="M3.0 3.3h10.0L3.0 12.7h10.0"/>'
        )
    elif key == "kimi":
        inner = (
            f'<path fill="{color}" d="M3.0 2.6h2.2v10.8H3.0V2.6Zm2.5 5.4 4.8-5.4h2.7L8.1 8l5.1 5.4h-2.8L5.5 8Z"/>'
            f'<circle cx="13.2" cy="3.6" r="1.4" fill="#38bdf8"/>'
        )
    elif key == "minimax":
        inner = (
            f'<g fill="{color}">'
            f'<rect x="2.2" y="5.5" width="2.2" height="5.5" rx="1"/>'
            f'<rect x="5.4" y="3.0" width="2.2" height="10.0" rx="1"/>'
            f'<rect x="8.6" y="4.5" width="2.2" height="7.5" rx="1"/>'
            f'<rect x="11.8" y="6.2" width="2.2" height="4.2" rx="1"/>'
            f"</g>"
        )
    elif key == "amazon":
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


def _approx_text_width(text: str, font_size: float) -> float:
    return len(text) * font_size * 0.56


def render_lens_table_svg(
    lineup: Dict[str, Any],
    lens_name: str,
    theme: str,
) -> str:
    """Render a high-contrast, Slopalytics & MyPriors inspired SVG leaderboard card."""
    dark = theme == "dark"
    ldata = (lineup.get("lenses") or {}).get(lens_name) or {}
    lens_mode = str(ldata.get("mode") or "")
    roles = ldata.get("roles") or {}
    core = [r for r in roles if roles[r].get("layer") == "A"]
    spec = [r for r in roles if roles[r].get("layer") != "A"]
    sections: List[Tuple[str, List[str]]] = []
    if core:
        sections.append(("CORE ENGINEERING", core))
    if spec:
        sections.append(("SPECIALISTS", spec))

    # Count lab winners for the Slopalytics top summary strip.
    lab_counts: Counter[str] = Counter()
    for rname in roles:
        cands = (roles.get(rname) or {}).get("candidates") or []
        if cands:
            lab_counts[_norm_lab(cands[0].get("family", ""))] += 1
    top_labs = lab_counts.most_common(5)

    # Slopalytics pure obsidian dark / MyPriors crisp paper light.
    bg = "#09090b" if dark else "#ffffff"
    strip_bg = "#0f0f12" if dark else "#faf9f5"
    sec_bg = "#111115" if dark else "#f5f4ee"
    border = "#232329" if dark else "#e4e2da"
    row_line = "#18181d" if dark else "#eeece4"
    ink = "#f4f4f5" if dark else "#161615"
    ink2 = "#d4d4d8" if dark else "#3f3f3a"
    muted = "#71717a" if dark else "#75736b"
    track = "#1d1d24" if dark else "#e8e6de"
    eff_bg = "#18181f" if dark else "#f1efe7"
    eff_ink = "#a1a1aa" if dark else "#57554d"
    lead_good = "#4ade80" if dark else "#15803d"
    lead_tight = "#fbbf24" if dark else "#b45309"

    width = 896
    top_h = 46
    col_h = 28
    sec_h = 26
    row_h = 48
    pad_bottom = 8
    total_rows = sum(len(rs) for _, rs in sections)
    height = top_h + col_h + len(sections) * sec_h + total_rows * row_h + pad_bottom

    font_sans = "-apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Helvetica, Arial, sans-serif"
    font_mono = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

    label = str(ldata.get("label") or lens_name)
    snap_date = str(lineup.get("snapshot_date") or "")
    metric_hdr = "TIME · SPEED" if lens_mode == "speed_first" else "COST · TIME"

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{_esc(label)} lineup leaderboard">',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{bg}" stroke="{border}"/>',
        f'  <path d="M1 6a5 5 0 0 1 5-5h{width - 12}a5 5 0 0 1 5 5v{top_h - 6}H1V6Z" fill="{strip_bg}"/>',
        f'  <line x1="1" y1="{top_h}" x2="{width - 1}" y2="{top_h}" stroke="{border}"/>',
    ]

    # Top Slopalytics-style lab-share summary strip (zero duplicate lens title!).
    lx = 20.0
    if top_labs:
        for lab_key, cnt in top_labs:
            lcol = _lab_color(lab_key, dark)
            lname_disp = LAB_DISPLAY.get(lab_key, lab_key.title())
            parts.append("  " + _lab_icon_svg(lab_key, lx, 15, 15, lcol, dark=dark))
            lx += 20
            parts.append(
                f'  <text x="{lx:.1f}" y="27" font-family="{font_sans}" font-size="12" font-weight="600" fill="{lcol}">{_esc(lname_disp)}</text>'
            )
            lx += _approx_text_width(lname_disp, 12.0) + 6
            parts.append(
                f'  <text x="{lx:.1f}" y="27" font-family="{font_mono}" font-size="12" font-weight="700" fill="{ink}">{cnt}</text>'
            )
            lx += len(str(cnt)) * 8 + 18
    else:
        parts.append(
            f'  <text x="20" y="27" font-family="{font_sans}" font-size="12" font-weight="600" fill="{muted}">{_esc(label)}</text>'
        )

    parts.append(
        f'  <text x="{width - 20}" y="27" text-anchor="end" font-family="{font_mono}" font-size="11" fill="{muted}">{_esc(lens_name)} · {_esc(snap_date)}</text>'
    )

    # Column header bar
    cy = top_h + 18.5
    parts.extend(
        [
            f'  <text x="20" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">ROLE</text>',
            f'  <text x="216" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">#1 PICK</text>',
            f'  <text x="480" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">SCORE &amp; GAP</text>',
            f'  <text x="720" y="{cy}" text-anchor="end" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">{metric_hdr}</text>',
            f'  <text x="744" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">RUNNER-UP</text>',
            f'  <line x1="1" y1="{top_h + col_h}" x2="{width - 1}" y2="{top_h + col_h}" stroke="{border}"/>',
        ]
    )

    y_cur = top_h + col_h
    for sec_idx, (sec_title, sec_roles) in enumerate(sections):
        # Section band
        if sec_idx > 0:
            parts.append(f'  <line x1="1" y1="{y_cur}" x2="{width - 1}" y2="{y_cur}" stroke="{border}"/>')
        parts.append(f'  <rect x="1" y="{y_cur}" width="{width - 2}" height="{sec_h}" fill="{sec_bg}"/>')
        parts.append(
            f'  <text x="20" y="{y_cur + 16.5}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.9" fill="{muted}">{_esc(sec_title)}</text>'
        )
        y_cur += sec_h
        parts.append(f'  <line x1="1" y1="{y_cur}" x2="{width - 1}" y2="{y_cur}" stroke="{row_line}"/>')

        for r_idx, rname in enumerate(sec_roles):
            y0 = y_cur
            y_cur += row_h
            if r_idx > 0:
                parts.append(f'  <line x1="16" y1="{y0}" x2="{width - 16}" y2="{y0}" stroke="{row_line}"/>')

            rdata = roles[rname]
            cands = rdata.get("candidates") or []
            sub = ROLE_SUBTITLES.get(rname, "")

            # Col 1: Role handle + plain-English subtitle
            parts.append(
                f'  <text x="20" y="{y0 + 21}" font-family="{font_mono}" font-size="12.5" font-weight="600" fill="{ink}">@{_esc(rname)}</text>'
            )
            if sub:
                parts.append(
                    f'  <text x="20" y="{y0 + 36}" font-family="{font_sans}" font-size="10.5" fill="{muted}">{_esc(sub)}</text>'
                )

            if not cands:
                reason = "Awaiting benchmark validation" if rdata.get("shadow_only") else "No eligible model in this lens"
                parts.append(
                    f'  <text x="216" y="{y0 + 28}" font-family="{font_sans}" font-size="12" font-style="italic" fill="{muted}">{reason}</text>'
                )
                continue

            top = cands[0]
            alt = next((c for c in cands[1:] if c["model_id"] != top["model_id"]), cands[1] if len(cands) > 1 else None)
            mcol = _model_color(top.get("family", ""), top["model_id"], dark)
            pretty_top = _pretty_model(top["model_id"])
            eff_txt = str(top["effort"])

            # Leave room for a second line when evidence comes from another effort.
            inferred = top.get("inferred_coverage_pct") or 0
            pick_y = y0 - 8 if inferred else y0
            parts.append("  " + _lab_icon_svg(top.get("family", ""), 216, pick_y + 15, 18, mcol, dark=dark))
            parts.append(
                f'  <text x="242" y="{pick_y + 28.5}" font-family="{font_sans}" font-size="13.5" font-weight="700" fill="{mcol}">{_esc(pretty_top)}</text>'
            )
            name_w = _approx_text_width(pretty_top, 13.8)
            chip_x = min(414.0, 242.0 + name_w + 10.0)
            chip_w = max(36.0, len(eff_txt) * 6.5 + 12.0)
            parts.append(
                f'  <rect x="{chip_x:.1f}" y="{pick_y + 15.5}" width="{chip_w:.1f}" height="17" rx="3" fill="{eff_bg}"/>'
            )
            parts.append(
                f'  <text x="{chip_x + chip_w / 2:.1f}" y="{pick_y + 27}" text-anchor="middle" font-family="{font_mono}" font-size="10" font-weight="500" fill="{eff_ink}">{_esc(eff_txt)}</text>'
            )
            if inferred:
                coverage = f"{top['direct_coverage_pct']:g}% direct · {inferred:g}% inferred"
                parts.append(
                    f'  <text x="242" y="{y0 + 37}" font-family="{font_sans}" font-size="10.5" fill="{ink2}">{coverage}</text>'
                )

            # Col 3: Score + Lead delta on top, crisp thin 4px MyPriors bar underneath (scaled 35..100 for real contrast)
            score_val = float(top["role_score"])
            parts.append(
                f'  <text x="480" y="{y0 + 22}" font-family="{font_mono}" font-size="13" font-weight="700" fill="{ink}">{score_val:.1f}</text>'
            )
            if alt:
                gap = score_val - float(alt["role_score"])
                delta = round(gap, 1)
                d_txt = "tie" if abs(delta) < 0.2 else f"{delta:+.1f}"
                if rdata.get("hysteresis_hold"):
                    precision = 2 if abs(gap) < 1 else 1
                    d_txt = f"held {gap:+.{precision}f}"
                d_col = lead_tight if delta < 2.0 else lead_good
                parts.append(
                    f'  <text x="606" y="{y0 + 22}" text-anchor="end" font-family="{font_mono}" font-size="10.5" font-weight="600" fill="{d_col}">{_esc(d_txt)}</text>'
                )

            bar_w = 126.0
            norm = max(0.06, min(1.0, (score_val - 35.0) / 65.0))
            fill_w = bar_w * norm
            parts.append(f'  <rect x="480" y="{y0 + 30}" width="{bar_w:.0f}" height="4" rx="2" fill="{track}"/>')
            parts.append(f'  <rect x="480" y="{y0 + 30}" width="{fill_w:.1f}" height="4" rx="2" fill="{mcol}"/>')

            # Col 4: Two-line crisp Cost / Time (or Time / Speed on fast lens)
            if lens_mode == "speed_first":
                line1 = _fmt_time(top.get("minutes_per_turn"))
                tok_s = top.get("output_tok_s")
                line2 = f"{tok_s:.0f} tok/s" if tok_s is not None else "speed n/a"
            else:
                line1 = _fmt_cost(top.get("effective_cents_per_turn"))
                t_str = _fmt_time(top.get("minutes_per_turn"))
                line2 = f"{t_str} / turn" if t_str != "-" else "-"
            parts.append(
                f'  <text x="720" y="{y0 + 21.5}" text-anchor="end" font-family="{font_mono}" font-size="12.5" font-weight="600" fill="{ink}">{_esc(line1)}</text>'
            )
            parts.append(
                f'  <text x="720" y="{y0 + 35.5}" text-anchor="end" font-family="{font_mono}" font-size="10" fill="{muted}">{_esc(line2)}</text>'
            )

            # Col 5: Two-line Runner-up with mini authentic logo + name on top, effort + score underneath
            if alt:
                acol = _model_color(alt.get("family", ""), alt["model_id"], dark)
                alt_name = _pretty_model(alt["model_id"])
                if len(alt_name) > 18:
                    alt_name = alt_name[:17] + "..."
                parts.append("  " + _lab_icon_svg(alt.get("family", ""), 744, y0 + 11, 13, acol, dark=dark))
                parts.append(
                    f'  <text x="762" y="{y0 + 21.5}" font-family="{font_sans}" font-size="11.5" font-weight="500" fill="{ink2}">{_esc(alt_name)}</text>'
                )
                parts.append(
                    f'  <text x="762" y="{y0 + 35.5}" font-family="{font_mono}" font-size="10" fill="{muted}">{_esc(alt["effort"])} · {float(alt["role_score"]):.1f}</text>'
                )
            else:
                parts.append(
                    f'  <text x="744" y="{y0 + 28}" font-family="{font_mono}" font-size="11" fill="{muted}">-</text>'
                )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_staging_table_svg(lineup: Dict[str, Any], theme: str) -> str:
    """Render a crisp Slopalytics & MyPriors styled SVG card for the Staging Queue."""
    dark = theme == "dark"
    staging = (lineup.get("staging_candidates") or [])[:12]

    bg = "#09090b" if dark else "#ffffff"
    strip_bg = "#0f0f12" if dark else "#faf9f5"
    border = "#232329" if dark else "#e4e2da"
    row_line = "#18181d" if dark else "#eeece4"
    ink = "#f4f4f5" if dark else "#161615"
    ink2 = "#d4d4d8" if dark else "#3f3f3a"
    muted = "#71717a" if dark else "#75736b"
    track = "#1d1d24" if dark else "#e8e6de"
    warn_bg = "#271d0e" if dark else "#f9edd9"
    warn_ink = "#f0b45a" if dark else "#9a580c"
    good_bg = "#0f2617" if dark else "#e3f3e8"
    good_ink = "#4ade80" if dark else "#15803d"

    width = 896
    top_h = 44
    col_h = 28
    row_h = 38
    pad_bottom = 8
    height = top_h + col_h + row_h * max(len(staging), 1) + pad_bottom
    font_sans = "-apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Helvetica, Arial, sans-serif"
    font_mono = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Staging Queue">',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{bg}" stroke="{border}"/>',
        f'  <path d="M1 6a5 5 0 0 1 5-5h{width - 12}a5 5 0 0 1 5 5v{top_h - 6}H1V6Z" fill="{strip_bg}"/>',
        f'  <line x1="1" y1="{top_h}" x2="{width - 1}" y2="{top_h}" stroke="{border}"/>',
        f'  <text x="20" y="26.5" font-family="{font_sans}" font-size="13" font-weight="600" fill="{ink}">Day-0 Quarantine ({len(lineup.get("staging_candidates") or [])} launches)</text>',
        f'  <text x="{width - 20}" y="26.5" text-anchor="end" font-family="{font_mono}" font-size="10.5" fill="{muted}">60% coverage &amp; 1.5% tool-error gate · {_esc(lineup.get("snapshot_date", ""))}</text>',
    ]

    cy = top_h + 18.5
    parts.extend(
        [
            f'  <text x="20" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">MODEL</text>',
            f'  <text x="280" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">LAB</text>',
            f'  <text x="382" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">COVERAGE (60% GATE)</text>',
            f'  <text x="542" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">STATUS</text>',
            f'  <text x="646" y="{cy}" font-family="{font_mono}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{muted}">GATE NOTES</text>',
            f'  <line x1="1" y1="{top_h + col_h}" x2="{width - 1}" y2="{top_h + col_h}" stroke="{border}"/>',
        ]
    )

    for idx, s in enumerate(staging):
        y0 = top_h + col_h + idx * row_h
        ym = y0 + row_h / 2.0 + 4.0
        if idx > 0:
            parts.append(f'  <line x1="16" y1="{y0}" x2="{width - 16}" y2="{y0}" stroke="{row_line}"/>')

        lcol = _lab_color(s.get("lab") or s.get("model_id", ""), dark)
        parts.append("  " + _lab_icon_svg(s.get("lab") or s.get("model_id", ""), 20, y0 + 11, 16, lcol, dark=dark))
        display = str(s.get("name") or s["model_id"])
        if len(display) > 27:
            display = display[:26] + "..."
        parts.append(f'  <text x="43" y="{ym:.1f}" font-family="{font_sans}" font-size="12" font-weight="600" fill="{ink}">{_esc(display)}</text>')
        parts.append(f'  <text x="280" y="{ym:.1f}" font-family="{font_sans}" font-size="11.5" fill="{ink2}">{_esc(s.get("lab", "-"))}</text>')

        cov = float(s.get("coverage_pct") or 0.0)
        bar_w = 96.0
        fill_w = max(3.0, min(bar_w, (cov / 100.0) * bar_w))
        gate_x = 382.0 + 0.60 * bar_w
        parts.append(f'  <rect x="382" y="{y0 + 17}" width="{bar_w:.0f}" height="4.5" rx="2.2" fill="{track}"/>')
        parts.append(f'  <rect x="382" y="{y0 + 17}" width="{fill_w:.1f}" height="4.5" rx="2.2" fill="{good_ink if cov >= 60 else lcol}"/>')
        parts.append(f'  <line x1="{gate_x:.1f}" y1="{y0 + 12}" x2="{gate_x:.1f}" y2="{y0 + 26}" stroke="{muted}" stroke-dasharray="2 2"/>')
        parts.append(f'  <text x="518" y="{ym:.1f}" text-anchor="end" font-family="{font_mono}" font-size="11.5" font-weight="600" fill="{ink}">{cov:.0f}%</text>')

        is_ready = s.get("status") == "ready_for_sort"
        pill_bg = good_bg if is_ready else warn_bg
        pill_ink = good_ink if is_ready else warn_ink
        pill_txt = "ready" if is_ready else "quarantined"
        parts.append(f'  <rect x="542" y="{y0 + 10}" width="88" height="18" rx="3" fill="{pill_bg}"/>')
        parts.append(f'  <text x="586" y="{y0 + 22.5}" text-anchor="middle" font-family="{font_mono}" font-size="10" font-weight="600" fill="{pill_ink}">{pill_txt}</text>')

        raw_reasons = [
            r.replace("coverage ", "cov ").replace("tool_error unmeasured", "tool_err n/a").replace("tool_error ", "err ")
            for r in (s.get("quarantine_reasons") or [])
        ]
        reasons = "; ".join(raw_reasons) or "ready for curation"
        if len(reasons) > 33:
            reasons = reasons[:32] + "..."
        parts.append(f'  <text x="646" y="{ym:.1f}" font-family="{font_mono}" font-size="10.5" fill="{muted}">{_esc(reasons)}</text>')

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _picture_block(light_path: str, dark_path: str, alt: str, lens_name: Optional[str] = None) -> List[str]:
    out = [
        "<p>",
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="{dark_path}" />',
        f'    <source media="(prefers-color-scheme: light)" srcset="{light_path}" />',
        f'    <img alt="{_esc(alt)}" src="{light_path}" width="100%" />',
        "  </picture>",
        "</p>",
    ]
    if lens_name:
        out.append(
            f'<p align="right"><sub>'
            f'<a href="profiles/by-lens/{lens_name}.json">Raw JSON (master)</a> &middot; '
            f'<a href="https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/{lens_name}.json">Pinned JSON (accepted)</a> &middot; '
            f'<a href="profiles/lineup.yaml">Full YAML</a>'
            f"</sub></p>"
        )
    return out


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
        for layer, label in (("A", "Core"), ("B", "Specialists")):
            handles = [f"`@{name}`" for name, role in primary["roles"].items() if role["layer"] == layer]
            if handles:
                lines.extend([f"**{label}** " + ", ".join(handles), ""])
        lines.append("### Standard Developer Subscriptions (`subs-standard`)")
        lines.append("")
        lines.extend(
            _picture_block(
                "assets/table-subs-standard-light.svg",
                "assets/table-subs-standard-dark.svg",
                "Standard Developer Subscriptions Lineup Leaderboard",
                lens_name="subs-standard",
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
                lens_name=lname,
            )
        )
        lines.append("")
        lines.append("</details>")
        lines.append("")

    # Concise LLM-authored analyst takeaways for key flagship roles in subs-standard
    if primary:
        key_roles = [r for r in ("advisor", "heavy", "orchestrator", "daily", "design", "vision") if r in (primary.get("roles") or {})]
        interp_lines: List[str] = []
        for r in key_roles:
            interp = ((primary["roles"][r]).get("interpretation") or {})
            if interp.get("summary"):
                interp_lines.append(f"- **`@{r}`:** {interp['summary']}")
        if interp_lines:
            lines.append("<details>")
            lines.append("<summary><strong>Analyst Notes</strong> (why #1 won, practical catches, and when to switch)</summary>")
            lines.append("")
            lines.extend(interp_lines)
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

    replay = _load_latest_replay(repo_root)
    if replay and isinstance(replay.get("summary"), dict):
        lines.append("")
        lines.append("<details>")
        lines.append(
            f"<summary><strong>Historical Replay Scorecard</strong> "
            f"({replay.get('releases_tested', 0)} release-date slices, "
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
