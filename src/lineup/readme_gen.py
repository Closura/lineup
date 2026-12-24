"""Render live markdown tables into README.md between marker comments."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

START_MARKER = "<!-- LINEUP:AUTOGEN:START -->"
END_MARKER = "<!-- LINEUP:AUTOGEN:END -->"


def render_tables_markdown(lineup: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append(
        f"_Snapshot: `{lineup['snapshot_date']}` · Channel: `{lineup['channel']}` · "
        f"Synthesis mode: `{lineup['synthesis_mode']}` · Updated: `{lineup['generated_at']}`_"
    )
    lines.append("")

    lens_order = ["subs-standard", "api-payg", "free-tier"]
    for lname in lens_order:
        ldata = (lineup.get("lenses") or {}).get(lname)
        if not ldata:
            continue
        lines.append(f"### Lens: `{lname}` — {ldata['label']}")
        lines.append("")
        lines.append("| Role | #1 Pick | Effort | Score | Est. Cost/Turn | Runner-Up | Providers |")
        lines.append("| --- | --- | --- | ---: | ---: | --- | --- |")
        for rname, rdata in (ldata.get("roles") or {}).items():
            cands = rdata.get("candidates") or []
            if not cands:
                lines.append(f"| `@{rname}` | _(none eligible)_ | — | — | — | — | — |")
                continue
            top = cands[0]
            alt = next((c for c in cands[1:] if c["model_id"] != top["model_id"]), cands[1] if len(cands) > 1 else None)
            second = f"`{alt['model_id']}` ({alt['effort']})" if alt else "—"
            cost_val = top.get("effective_cents_per_turn")
            cost_str = "$0" if cost_val == 0 else (f"{cost_val:.2f}¢" if cost_val is not None else "n/a")
            provs = ", ".join(sorted((top.get("providers") or {}).keys()))
            lines.append(
                f"| `@{rname}` | `{top['model_id']}` | `{top['effort']}` | "
                f"{top['role_score']:.1f} | {cost_str} | {second} | {provs} |"
            )
        lines.append("")

    staging = lineup.get("staging_candidates") or []
    lines.append("### Staging Queue (Recently Released Models)")
    lines.append("")
    if not staging:
        lines.append("_No unsorted frontier releases currently in staging._")
    else:
        lines.append("| Model | Lab | Released | AA Score | Coverage | Status | Quarantine Reasons |")
        lines.append("| --- | --- | --- | ---: | ---: | --- | --- |")
        for s in staging[:12]:
            aa = f"{s['aa_score']:.1f}" if s.get("aa_score") is not None else "—"
            reasons = "; ".join(s.get("quarantine_reasons") or []) or "ready"
            lines.append(
                f"| `{s['model_id']}` | {s['lab']} | {s['release_date']} | {aa} | "
                f"{s['coverage_pct']:.0f}% | `{s['status']}` | {reasons} |"
            )
    lines.append("")
    return "\n".join(lines)


def update_readme(readme_path: Path, lineup: Dict[str, Any]) -> None:
    content = readme_path.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        raise ValueError(f"{readme_path}: missing {START_MARKER} / {END_MARKER} markers")
    before, rest = content.split(START_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    block = render_tables_markdown(lineup)
    updated = f"{before}{START_MARKER}\n{block}\n{END_MARKER}{after}"
    readme_path.write_text(updated, encoding="utf-8")
