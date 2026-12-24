"""Evidence-backed deterministic interpretation engine for compiled role picks.

Generates grounded, non-hallucinated `interpretation` blocks for every compiled
(lens, role) directly from live Priors benchmark percentiles, wall-clock latency
and cost ratios, behavioral coherence benchmarks, failure-mode triage, and cited
qualitative dossiers. Every claim is tied to exact numbers from the snapshot.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from lineup.compiler import benchmark_percentiles, index_snapshot

BENCH_LABELS: Dict[str, str] = {
    "aa-frontiercode-2-0": "FrontierCode 2.0",
    "aa-terminalbench-v4-1": "Terminal-Bench 4.1",
    "frontierswe-v2": "FrontierSWE v2",
    "swe-atlas-v1-1": "SWE-Atlas v1.1",
    "aa-automationbench-aa": "AutomationBench",
    "aa-briefcase": "Briefcase",
    "aa-terminalbench-science": "TB-Science",
    "aa-mlcr-aa": "Long-Context Recall (MLCR)",
    "aa-hle-diamond": "HLE Diamond",
    "honeybench-v0.2.2": "HoneyBench",
    "misalignmentbench": "MisalignmentBench",
    "aa-omniscience-v1-1-non-hallucination": "Omniscience Non-Hallucination",
    "colleague-bench": "ColleagueBench",
    "corpo-index-orchestrator": "Corpo Orchestrator",
    "frontiermemory-v1.2": "FrontierMemory",
    "arena-agent-steerability": "Agent Steerability",
    "bsbench-v2": "BSBench v2",
    "yesman": "YesMan Anti-Sycophancy",
    "arena-webdev": "WebDev Arena",
    "frontier-design": "Frontier Design",
    "designarena-hii": "DesignArena HII",
    "frontier-design-critique": "Design Critique",
    "frontier-design-slop": "Design Anti-Slop",
    "clutterbench-raw": "ClutterBench",
    "aa-3d": "AA 3D",
    "bg-cadbench": "CADBench",
    "blueprintbench-2": "BlueprintBench 2",
    "voxelbench-text": "VoxelBench",
    "arena-text-creative-writing": "Creative Writing Arena",
    "mazur-creative-writing": "Mazur Writing",
    "bh-slop-index": "Slop Index",
    "workability-writing": "Workability Writing",
    "aa-deepsec-bench": "DeepSecBench",
    "vals-finance-index": "Vals Finance",
    "vendingbench-2": "VendingBench 2",
    "vals-srebench": "Vals SREBench",
    "aa-cwe-bench": "CWE-Bench",
    "aa-mka": "Multimodal Knowledge (MKA)",
    "aa-gdp-pdf": "GDP-PDF",
    "chartography": "Chartography",
    "epoch-furniture-assembly": "Furniture Assembly",
    "humanitys-sixth-sense": "Humanity's Sixth Sense",
}

COHERENCE_BENCHES = (
    ("aa-omniscience-v1-1-non-hallucination", "non-hallucination (Omniscience)"),
    ("misalignmentbench", "alignment coherence (MisalignmentBench)"),
    ("bsbench-v2", "BS detection (BSBench v2)"),
    ("yesman", "anti-sycophancy (YesMan)"),
    ("aa-mlcr-aa", "dense long-context recall (MLCR)"),
)


def _label(bid: str) -> str:
    return BENCH_LABELS.get(bid, bid)


def _fmt_cost(cents: Optional[float]) -> str:
    if cents == 0:
        return "$0"
    if cents is None:
        return "n/a"
    if cents >= 100:
        return f"${cents / 100.0:.2f}"
    return f"{cents:.2f}c"


def _fmt_time(mins: Optional[float]) -> str:
    if mins is None:
        return "n/a"
    if mins < 1.0:
        return f"{round(mins * 60)}s"
    return f"{mins:.1f}m"


def _variant_pct(
    ve_pcts: Dict[Tuple[str, str], float],
    m_best: Dict[str, Tuple[float, str]],
    model_id: str,
    effort: str,
) -> Optional[float]:
    if (model_id, effort) in ve_pcts:
        return ve_pcts[(model_id, effort)]
    if model_id in m_best:
        best_eff = m_best[model_id][1]
        return ve_pcts.get((model_id, best_eff))
    return None


def attach_interpretations(
    lineup: Dict[str, Any],
    snapshot: Dict[str, Any],
    roles_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Attach grounded `interpretation` objects to every compiled `(lens, role)`."""
    idx = index_snapshot(snapshot)
    bench_cache: Dict[str, Tuple[Dict[Tuple[str, str], float], Dict[str, Tuple[float, str]]]] = {}

    def get_b(bid: str) -> Tuple[Dict[Tuple[str, str], float], Dict[str, Tuple[float, str]]]:
        if bid not in bench_cache:
            bench_cache[bid] = benchmark_percentiles(idx, bid)
        return bench_cache[bid]

    roles_meta = roles_cfg.get("roles") or {}
    models_meta = lineup.get("models") or {}

    for lens_name, ldata in (lineup.get("lenses") or {}).items():
        lens_mode = ldata.get("mode", "api_raw")
        for role_name, rdata in (ldata.get("roles") or {}).items():
            cands = rdata.get("candidates") or []
            if not cands:
                rdata["interpretation"] = {
                    "summary": f"No curated model currently clears all {lens_name} gates for @{role_name}.",
                    "why_won": "No eligible candidates met the minimum 50% benchmark coverage, tool-error, and lens constraints.",
                    "catch": "Consider switching to a broader lens or lowering the strict cost/latency cap.",
                    "when_to_switch": "Inspect the subs-standard or unlimited lens for available models on this role.",
                    "evidence_points": [],
                }
                continue

            top = cands[0]
            alt = next((c for c in cands[1:] if c["model_id"] != top["model_id"]), None)
            xf_alt = next((c for c in cands[1:] if c["family"] != top["family"]), alt)
            weights = (roles_meta.get(role_name) or {}).get("weights") or {}

            evidence_points: List[str] = []

            # 1. Why #1 won: identify strongest benchmark drivers vs runner-up.
            deltas: List[Tuple[float, str, float, Optional[float]]] = []
            for bid, w in weights.items():
                ve_pcts, m_best = get_b(bid)
                p_top = _variant_pct(ve_pcts, m_best, top["model_id"], top["effort"])
                p_alt = _variant_pct(ve_pcts, m_best, alt["model_id"], alt["effort"]) if alt else None
                if p_top is not None:
                    diff = (p_top - p_alt) if p_alt is not None else p_top
                    deltas.append((diff * float(w), bid, p_top, p_alt))

            deltas.sort(key=lambda x: x[0], reverse=True)
            pos_drivers = [d for d in deltas if (d[3] is None or d[2] >= d[3] + 1.5)][:3]
            if not pos_drivers:
                pos_drivers = deltas[:2]

            driver_phrases: List[str] = []
            for _, bid, p_top, p_alt in pos_drivers[:2]:
                if p_alt is not None:
                    driver_phrases.append(f"{_label(bid)} ({p_top:.0f} vs {p_alt:.0f} pct)")
                    evidence_points.append(
                        f"{_label(bid)}: {top['model_id']}@{top['effort']} {p_top:.1f} pct vs {alt['model_id']}@{alt['effort']} {p_alt:.1f} pct"
                    )
                else:
                    driver_phrases.append(f"{_label(bid)} ({p_top:.0f} pct)")
                    evidence_points.append(f"{_label(bid)}: {top['model_id']}@{top['effort']} {p_top:.1f} pct")

            if alt:
                margin = round(top["role_score"] - alt["role_score"], 1)
                lead_txt = (
                    f"edges #{cands.index(alt) + 1} {alt['model_id']}@{alt['effort']} in a near-tie ({top['role_score']:.1f} vs {alt['role_score']:.1f})"
                    if margin < 0.1
                    else f"leads #{cands.index(alt) + 1} {alt['model_id']}@{alt['effort']} by +{margin:.1f} pts ({top['role_score']:.1f} vs {alt['role_score']:.1f})"
                )
                why_parts = [f"{top['model_id']}@{top['effort']} {lead_txt}"]
                if driver_phrases:
                    why_parts.append(f"driven by {' and '.join(driver_phrases)}")
                if lens_mode == "speed_first" and top.get("minutes_per_turn") is not None:
                    tok_note = f" at {top['output_tok_s']:.0f} tok/s" if top.get("output_tok_s") else ""
                    why_parts.append(f"while staying at {_fmt_time(top['minutes_per_turn'])}/turn{tok_note}")
                why_won = ", ".join(why_parts) + "."
            else:
                why_won = (
                    f"{top['model_id']}@{top['effort']} is the sole qualifying pick at {top['role_score']:.1f} "
                    f"({top['coverage_pct']:.0f}% benchmark coverage)."
                )

            # 2. The honest catch: latency, coherence deficits, failure triage, coverage, or cost.
            catches: List[str] = []
            top_mins = top.get("minutes_per_turn")
            alt_mins = alt.get("minutes_per_turn") if alt else None
            if top_mins is not None and alt_mins is not None and alt_mins > 0 and top_mins >= alt_mins * 1.45 and (top_mins - alt_mins) >= 1.5:
                ratio = top_mins / alt_mins
                catches.append(
                    f"{_fmt_time(top_mins)}/turn is {ratio:.1f}x slower than {alt['model_id']}@{alt['effort']} ({_fmt_time(alt_mins)})"
                )
                evidence_points.append(
                    f"Turn latency: {top['model_id']}@{top['effort']} {_fmt_time(top_mins)} vs {alt['model_id']}@{alt['effort']} {_fmt_time(alt_mins)}"
                )

            # Check behavioral coherence & non-hallucination gaps vs a competitive runner-up (<= 12 pts behind).
            comp_xf = next(
                (c for c in cands[1:] if c["family"] != top["family"] and (top["role_score"] - c["role_score"]) <= 12.0),
                None,
            )
            comp_alt = alt if (alt and (top["role_score"] - alt["role_score"]) <= 12.0) else None
            coh_ref = comp_xf or comp_alt
            coh_disadvantages: List[Tuple[float, str, float, float]] = []
            if coh_ref:
                for bid, blabel in COHERENCE_BENCHES:
                    ve_pcts, m_best = get_b(bid)
                    p_top = _variant_pct(ve_pcts, m_best, top["model_id"], top["effort"])
                    p_ref = _variant_pct(ve_pcts, m_best, coh_ref["model_id"], coh_ref["effort"])
                    if p_top is not None and p_ref is not None and (p_ref - p_top) >= 12.0:
                        coh_disadvantages.append((p_ref - p_top, blabel, p_top, p_ref))
                coh_disadvantages.sort(reverse=True)
                if coh_disadvantages:
                    _, blabel, p_top, p_ref = coh_disadvantages[0]
                    catches.append(
                        f"trails {coh_ref['model_id']} on {blabel} ({p_top:.0f} vs {p_ref:.0f} pct)"
                    )
                    evidence_points.append(
                        f"Coherence check ({blabel}): {top['model_id']} {p_top:.1f} pct vs {coh_ref['model_id']} {p_ref:.1f} pct"
                    )

            triage = top.get("failure_triage") or []
            if triage:
                first_t = triage[0]
                verdict_txt = str(first_t.get("verdict") or "").replace("_", " ")
                catches.append(f"triage flag: {first_t['title']} ({verdict_txt})")
                evidence_points.append(f"Failure triage: {first_t['title']} [{first_t['classification']} -> {verdict_txt}]")

            if alt and top["coverage_pct"] < 80.0 and alt["coverage_pct"] >= top["coverage_pct"] + 15.0:
                catches.append(
                    f"lower benchmark coverage ({top['coverage_pct']:.0f}% vs {alt['model_id']} {alt['coverage_pct']:.0f}%)"
                )

            top_cost = top.get("effective_cents_per_turn")
            alt_cost = alt.get("effective_cents_per_turn") if alt else None
            if (
                lens_mode not in ("free_only", "cost_blind")
                and top_cost is not None
                and alt_cost is not None
                and top_cost > 0
                and alt_cost < top_cost * 0.65
                and len(catches) < 2
            ):
                catches.append(
                    f"costs {_fmt_cost(top_cost)}/turn vs {_fmt_cost(alt_cost)} for {alt['model_id']}@{alt['effort']}"
                )

            ctx = (models_meta.get(top["model_id"]) or {}).get("context") or {}
            if not catches:
                if ctx.get("auto_compact_at"):
                    catches.append(
                        f"No major benchmark deficits; compact sessions near {round(ctx['auto_compact_at'] / 1000)}k tokens to avoid context-cliff degradation."
                    )
                else:
                    catches.append("No material benchmark or qualitative deficits detected in current snapshot.")
                catch_str = catches[0]
            else:
                joined = "; ".join(catches[:2])
                catch_str = joined[0].upper() + joined[1:] + "."

            # 3. Concrete when-to-switch recommendation.
            switch_target = coh_ref if coh_disadvantages else alt
            if switch_target:
                reasons: List[str] = []
                if coh_disadvantages and switch_target is coh_ref:
                    _, blabel, p_top, p_ref = coh_disadvantages[0]
                    reasons.append(f"higher {blabel} ({p_ref:.0f} vs {p_top:.0f} pct)")
                s_mins = switch_target.get("minutes_per_turn")
                if top_mins is not None and s_mins is not None and s_mins <= top_mins * 0.72:
                    reasons.append(f"faster turns ({_fmt_time(s_mins)} vs {_fmt_time(top_mins)})")
                s_cost = switch_target.get("effective_cents_per_turn")
                if (
                    lens_mode not in ("free_only", "cost_blind")
                    and top_cost is not None
                    and s_cost is not None
                    and top_cost > 0
                    and s_cost <= top_cost * 0.70
                ):
                    reasons.append(f"lower cost ({_fmt_cost(s_cost)} vs {_fmt_cost(top_cost)})")
                if switch_target["coverage_pct"] >= top["coverage_pct"] + 15.0:
                    reasons.append(f"fuller eval coverage ({switch_target['coverage_pct']:.0f}%)")
                if (roles_meta.get(role_name) or {}).get("cross_family") and switch_target["family"] != top["family"]:
                    reasons.append("cross-family review independence")
                if not reasons:
                    reasons.append(f"a close second at {switch_target['role_score']:.1f} from a different model")
                when_to_switch = (
                    f"Switch to {switch_target['model_id']}@{switch_target['effort']} "
                    f"({switch_target['role_score']:.1f}, {_fmt_time(s_mins)}) when you need {' and '.join(reasons[:2])}."
                )
            else:
                when_to_switch = "No runner-up currently clears this lens's gates; compare against subs-standard or unlimited."

            # 4. Crisp 1-sentence evidence-backed summary.
            if alt and driver_phrases:
                margin = round(top["role_score"] - alt["role_score"], 1)
                margin_tag = "near-tie" if margin < 0.1 else f"+{margin:.1f} overall"
                if coh_disadvantages and coh_ref:
                    _, blabel, p_top, p_ref = coh_disadvantages[0]
                    summary = (
                        f"Based on {driver_phrases[0]} ({margin_tag}), {top['model_id']}@{top['effort']} takes #1, "
                        f"though {coh_ref['model_id']} leads on {blabel} ({p_ref:.0f} vs {p_top:.0f} pct)."
                    )
                elif top_mins is not None and alt_mins is not None and alt_mins > 0 and top_mins >= alt_mins * 1.5:
                    summary = (
                        f"Based on {driver_phrases[0]} ({margin_tag}), {top['model_id']}@{top['effort']} takes #1; "
                        f"pick {alt['model_id']}@{alt['effort']} if {_fmt_time(top_mins)}/turn is too slow."
                    )
                else:
                    summary = (
                        f"Based on {driver_phrases[0]}, {top['model_id']}@{top['effort']} holds #1 ({margin_tag}) "
                        f"at {_fmt_cost(top_cost)} and {_fmt_time(top_mins)}/turn."
                    )
            else:
                summary = (
                    f"{top['model_id']}@{top['effort']} leads @{role_name} at {top['role_score']:.1f} "
                    f"({_fmt_cost(top_cost)}, {_fmt_time(top_mins)}/turn)."
                )

            rdata["interpretation"] = {
                "summary": summary,
                "why_won": why_won,
                "catch": catch_str,
                "when_to_switch": when_to_switch,
                "evidence_points": evidence_points[:5],
            }

    return lineup
