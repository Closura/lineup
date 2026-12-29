"""LLM-powered (hash-cached) and evidence-grounded analyst insight engine.

Builds a structured evidence packet for every compiled `(lens, role)` from the live
Priors snapshot, behavioral coherence benchmarks, failure-mode triage, and cited
qualitative dossiers. Insights are authored by an LLM (via any OpenAI-compatible
endpoint) and cached by canonical input SHA-256 in `data/interpretations.json` so
unchanged roles cost zero tokens and produce zero CI diff churn. When an uncached
synthetic fixture is compiled offline with no LLM configured, a concise grounded
fallback is used.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from lineup.compiler import benchmark_percentiles, index_snapshot

PROMPT_VERSION = "v4-compiled-winner"

BENCH_LABELS: Dict[str, str] = {
    "aa-frontiercode-2-0": "FrontierCode 2.0",
    "aa-terminalbench-v4-1": "Terminal-Bench 4.1",
    "frontierswe-v2": "FrontierSWE v2",
    "swe-atlas-v1-1": "SWE-Atlas v1.1",
    "aa-automationbench-aa": "AutomationBench",
    "aa-briefcase": "Briefcase",
    "aa-terminalbench-science": "TB-Science",
    "vals-legal-research": "Vals Legal Research",
    "aa-harvey-lab-aa": "Harvey LAB",
    "vals-legalbench": "LegalBench",
    "aa-omniscience-v1-1-law": "Omniscience Law",
    "aa-frontierphysics": "FrontierPhysics",
    "aa-critpt-v2": "CritPt v2",
    "vals-proofbench-v1.1": "ProofBench 1.1",
    "frontiermath-tiers-1-3-v2": "FrontierMath tiers 1-3",
    "frontiermath-tier-4-v2": "FrontierMath tier 4",
    "aa-mlcr-aa": "MLCR Long-Context",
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
    "arena-webdev-html": "Arena WebDev HTML",
    "arena-webdev-react": "Arena WebDev React",
    "arena-image-to-webdev": "Arena Image to WebDev",
    "aa-code2video-aa": "Code2Video-AA",
    "tastebench-visual-design-slides": "TasteBench Slides",
    "tastebench-visual-design-own-world": "TasteBench Original Design",
    "tastebench-visual-design-websites": "TasteBench Websites",
    "tastebench-visual-design-web-apps": "TasteBench Web Apps",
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
    "aa-mka": "Multimodal Knowledge",
    "aa-gdp-pdf": "GDP-PDF",
    "chartography": "Chartography",
    "epoch-furniture-assembly": "Furniture Assembly",
    "humanitys-sixth-sense": "Humanity's Sixth Sense",
}

COHERENCE_BENCHES = (
    ("aa-omniscience-v1-1-non-hallucination", "Omniscience non-hallucination"),
    ("misalignmentbench", "MisalignmentBench coherence"),
    ("bsbench-v2", "BSBench v2"),
    ("yesman", "YesMan anti-sycophancy"),
    ("aa-mlcr-aa", "MLCR dense recall"),
)

ANALYST_SYSTEM_PROMPT = """You write short, sharp practitioner notes for Closura Lineup, an open-source registry mapping AI agent roles to concrete models and effort tiers.

Write like an experienced staff engineer giving blunt, practical advice on which model to actually run and what you will feel in production.

Hard rules:
Explain the supplied winner (top_candidates[0]). Never re-rank candidates by price, speed or score.
The shortlist is incomplete. Compare per-turn costs for named candidates and avoid price superlatives.
If hysteresis_hold is true, the incumbent stayed first because the challenger did not clear the switch threshold.
Start summary with "Run " followed by the exact winner tag (model_id@effort), then a space and your advice.
Never suggest switching to the winner. Use exact model_id@effort tags for alternatives.
Benchmark values are percentile ranks. Never express them as percentages, accuracy or win rates.
Always name the measured effort when citing a rank. A borrowed rank is an estimate for the selected effort.
1. Ground every single number, benchmark name, latency, price, and dossier fact strictly in the supplied JSON packet. Never invent numbers or external facts.
2. Never use em dashes (no "—" or "--") and never use robotic template phrases ("Based on X, Y takes #1", "delve", "stands out", "testament", "impressive", "notably", "solid choice", "in summary", "boasts", "leveraging").
3. Translate numbers into human engineering judgment: explain what the gap actually means in practice (e.g., a 0.6-pt dead heat vs a 14-pt blowout, refusal quirks vs clean coherence, 24-minute max turns vs 7-minute turns, free-tier ceiling).
4. Keep every field tight and direct:
   - "summary": 1 to 2 crisp sentences (<= 230 chars). State the real verdict and key trade-off clearly.
   - "why_won": 1 crisp sentence (<= 190 chars). The concrete benchmark or speed/cost edge that earned #1.
   - "catch": 1 crisp sentence (<= 190 chars). The single honest flaw or operational catch you will actually feel.
   - "when_to_switch": 1 crisp sentence (<= 190 chars). A concrete trigger for picking #2 or the cross-family alternative instead.
5. Return strict JSON matching: {"summary": "...", "why_won": "...", "catch": "...", "when_to_switch": "..."}."""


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


def _clean_text(text: Any) -> str:
    s = str(text or "").strip()
    s = s.replace("\u2014", " - ").replace("\u2013", "-")
    s = re.sub(r"\s+", " ", s).strip()
    return s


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


def _packet_hash(packet: Dict[str, Any]) -> str:
    raw = json.dumps({"v": PROMPT_VERSION, "packet": packet}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _matches_winner(note: Dict[str, Any], winner: str) -> bool:
    summary = _clean_text(note.get("summary"))
    switch = _clean_text(note.get("when_to_switch"))
    return summary.startswith(f"Run {winner} ") and not re.search(
        rf"\b(?:switch to|swap to|try|use|run) {re.escape(winner)}\b", switch, re.I
    )


def call_analyst_llm(
    packet: Dict[str, Any],
    *,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float = 45.0,
) -> Tuple[Dict[str, str], str]:
    """Call an OpenAI-compatible chat endpoint to author an analyst insight."""
    url = (base_url or os.environ.get("LINEUP_LLM_BASE_URL") or "").rstrip("/")
    key = api_key if api_key is not None else os.environ.get("LINEUP_LLM_API_KEY", "")
    mdl = model or os.environ.get("LINEUP_LLM_MODEL") or ""
    if not url or not mdl:
        raise RuntimeError("LLM interpretation requires LINEUP_LLM_BASE_URL and LINEUP_LLM_MODEL")

    payload = {
        "model": mdl,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": ANALYST_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(packet, indent=2)},
        ],
    }
    headers = {"Content-Type": "application/json", "User-Agent": "closura-lineup/0.2"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    req = urllib.request.Request(
        f"{url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    max_attempts = int(os.environ.get("LINEUP_LLM_RETRIES", "4"))
    last_exc: Optional[Exception] = None
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                body = json.loads(resp.read().decode("utf-8"))
            content = ((body.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            m = re.search(r"\{.*\}", str(content), re.S)
            parsed = json.loads(m.group(0) if m else str(content))
            if not isinstance(parsed, dict) or not parsed.get("summary"):
                raise ValueError("LLM returned empty or malformed insight JSON")
            out = {
                "summary": _clean_text(parsed.get("summary")),
                "why_won": _clean_text(parsed.get("why_won")),
                "catch": _clean_text(parsed.get("catch")),
                "when_to_switch": _clean_text(parsed.get("when_to_switch")),
            }
            return out, f"llm:{mdl}"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError, json.JSONDecodeError) as exc:
            last_exc = exc
            if attempt + 1 < max_attempts:
                time.sleep(min(12.0, 1.5 * (attempt + 1)))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def _fallback_insight(packet: Dict[str, Any]) -> Dict[str, Any]:
    """Concise offline fallback used only when no cached LLM note or API endpoint is available."""
    cands = packet.get("top_candidates") or []
    if not cands:
        return {
            "summary": f"No curated model currently clears all {packet['lens']} gates for @{packet['role']}.",
            "why_won": "No candidate met the minimum 50% coverage, tool-error, and lens constraints.",
            "catch": "Switch to a broader lens if you need coverage on this role.",
            "when_to_switch": "Check subs-standard or unlimited for qualifying models.",
            "author": "fallback",
        }

    top = cands[0]
    alt = cands[1] if len(cands) > 1 else None
    drivers = packet.get("top_benchmark_edges") or []
    coh_gaps = packet.get("coherence_gaps") or []
    triage = top.get("failure_triage") or []

    top_tag = f"{top['model_id']}@{top['effort']}"
    alt_tag = f"{alt['model_id']}@{alt['effort']}" if alt else None

    if packet.get("hysteresis_hold"):
        why_won = f"{top_tag} stays first because the challenger did not clear the threshold for switching."
    elif alt and drivers:
        d0 = drivers[0]
        why_won = (f"{top_tag} scores {top['role_score']:.1f} vs {alt_tag} at {alt['role_score']:.1f}. "
                   f"{d0['comparison']}.")
    elif alt:
        why_won = f"{top_tag} leads {alt_tag} at {top['role_score']:.1f} vs {alt['role_score']:.1f}."
    else:
        why_won = f"{top_tag} is the only qualifying pick here ({top['role_score']:.1f}, {top['coverage_pct']:.0f}% coverage)."

    if coh_gaps:
        g = coh_gaps[0]
        catch = g["comparison"] + "."
    elif triage:
        t0 = triage[0]
        catch = f"Carries an active triage flag: {t0['title']} ({t0['verdict'].replace('_', ' ')})."
    elif alt and top.get("minutes_per_turn") and alt.get("minutes_per_turn") and top["minutes_per_turn"] >= alt["minutes_per_turn"] * 1.45:
        catch = f"Runs noticeably slower at {_fmt_time(top['minutes_per_turn'])}/turn vs {_fmt_time(alt['minutes_per_turn'])} for {alt_tag}."
    elif top["coverage_pct"] < 100:
        catch = f"Available results cover {top['coverage_pct']:g}% of the role's benchmark weight."
    elif top.get("auto_compact_at"):
        catch = f"Compact sessions near {round(top['auto_compact_at'] / 1000)}k tokens."
    else:
        catch = "No major benchmark or qualitative warning flags in this snapshot."

    if coh_gaps:
        g = coh_gaps[0]
        when_to_switch = f"Swap to {g['challenger']} when {g['benchmark']} matters more than peak role score."
    elif alt:
        when_to_switch = f"For a second opinion, try {alt_tag} ({alt['role_score']:.1f}, {_fmt_time(alt.get('minutes_per_turn'))})."
    else:
        when_to_switch = "Compare subs-standard or unlimited if you need a backup model."

    summary = f"{why_won} {catch}"
    return {
        "summary": _clean_text(summary),
        "why_won": _clean_text(why_won),
        "catch": _clean_text(catch),
        "when_to_switch": _clean_text(when_to_switch),
        "author": "fallback",
    }


def _load_cache(cache_path: Optional[Path]) -> Dict[str, Any]:
    if not cache_path or not cache_path.exists():
        return {"version": PROMPT_VERSION, "entries": {}}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), dict):
            return data
    except Exception:
        pass
    return {"version": PROMPT_VERSION, "entries": {}}


def _save_cache(cache_path: Path, cache: Dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    ordered_entries = {k: cache["entries"][k] for k in sorted(cache["entries"].keys())}
    payload = {"version": PROMPT_VERSION, "entries": ordered_entries}
    cache_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def attach_interpretations(
    lineup: Dict[str, Any],
    snapshot: Dict[str, Any],
    roles_cfg: Dict[str, Any],
    *,
    dossiers: Optional[Dict[str, Dict[str, Any]]] = None,
    cache_path: Optional[Path] = None,
    use_llm: bool = False,
    force_refresh: bool = False,
    llm_caller: Optional[Callable[[Dict[str, Any]], Tuple[Dict[str, str], str]]] = None,
    max_workers: int = 6,
) -> Dict[str, Any]:
    """Attach grounded analyst `interpretation` objects to every compiled `(lens, role)`."""
    idx = index_snapshot(snapshot)
    bench_cache: Dict[str, Tuple[Dict[Tuple[str, str], float], Dict[str, Tuple[float, str]]]] = {}
    unspecified: Dict[str, set] = {}

    def get_b(bid: str) -> Tuple[Dict[Tuple[str, str], float], Dict[str, Tuple[float, str]]]:
        if bid not in bench_cache:
            unspecified[bid] = set()
            bench_cache[bid] = benchmark_percentiles(idx, bid, unspecified=unspecified[bid])
        return bench_cache[bid]

    roles_meta = roles_cfg.get("roles") or {}
    models_meta = lineup.get("models") or {}
    dossiers_map = dossiers or {}
    cache = _load_cache(cache_path)
    entries: Dict[str, Any] = cache.setdefault("entries", {})

    llm_enabled = bool(
        llm_caller is not None
        or (use_llm and os.environ.get("LINEUP_LLM_BASE_URL") and os.environ.get("LINEUP_LLM_MODEL"))
    )

    jobs: List[Tuple[str, str, str, Dict[str, Any], Dict[str, Any], List[str]]] = []

    for lens_name, ldata in (lineup.get("lenses") or {}).items():
        lens_mode = ldata.get("mode", "api_raw")
        lens_label = ldata.get("label", lens_name)
        for role_name, rdata in (ldata.get("roles") or {}).items():
            cands = rdata.get("candidates") or []
            if rdata.get("shadow_only"):
                rdata["interpretation"] = {
                    "summary": rdata["summary"], "why_won": "No source has cleared validation.",
                    "catch": "Candidate results appear only in design replay.",
                    "when_to_switch": "Wait for a validated board before routing this role.",
                    "evidence_points": [], "author": "fallback",
                }
                continue
            if not cands:
                rdata["interpretation"] = {
                    "summary": f"No curated model currently clears all {lens_name} gates for @{role_name}.",
                    "why_won": "No candidate met the minimum 50% coverage, tool-error, and lens constraints.",
                    "catch": "Switch to a broader lens if you need coverage on this role.",
                    "when_to_switch": "Check subs-standard or unlimited for qualifying models.",
                    "evidence_points": [],
                    "author": "fallback",
                }
                continue

            top = cands[0]
            alt = next((c for c in cands[1:] if c["model_id"] != top["model_id"]), None)
            weights = (roles_meta.get(role_name) or {}).get("weights") or {}
            evidence_points: List[str] = []

            def measured(bid, candidate):
                pcts, best = get_b(bid)
                mid, effort = candidate["model_id"], candidate["effort"]
                source = effort if (mid, effort) in pcts else best[mid][1]
                if (mid, source) in unspecified[bid]:
                    return f"{mid} (effort unknown, inferred for {effort})"
                if (mid, effort) in pcts:
                    return f"{mid}@{effort}"
                return f"{mid}@{best[mid][1]} (inferred for {effort})"

            # Collect top benchmark drivers (positive & negative vs runner-up).
            deltas: List[Tuple[float, str, float, Optional[float]]] = []
            for bid, w in weights.items():
                ve_pcts, m_best = get_b(bid)
                p_top = _variant_pct(ve_pcts, m_best, top["model_id"], top["effort"])
                p_alt = _variant_pct(ve_pcts, m_best, alt["model_id"], alt["effort"]) if alt else None
                if p_top is not None:
                    diff = (p_top - p_alt) if p_alt is not None else p_top
                    deltas.append((diff * float(w), bid, p_top, p_alt))
            deltas.sort(key=lambda x: x[0], reverse=True)

            top_edges: List[Dict[str, Any]] = []
            for _, bid, p_top, p_alt in deltas[:3]:
                comparison = f"{_label(bid)} percentile rank: {measured(bid, top)} {p_top:.1f}"
                if p_alt is not None:
                    comparison += f" vs {measured(bid, alt)} {p_alt:.1f}"
                evidence_points.append(comparison)
                top_edges.append(
                    {
                        "benchmark": _label(bid),
                        "comparison": comparison,
                        "winner_pct": round(p_top, 1),
                        "runner_up_pct": round(p_alt, 1) if p_alt is not None else None,
                    }
                )

            runner_up_edges: List[Dict[str, Any]] = []
            if alt:
                for _, bid, p_top, p_alt in reversed(deltas[-2:]):
                    if p_alt is not None and p_alt >= p_top + 4.0:
                        runner_up_edges.append(
                            {
                                "benchmark": _label(bid),
                                "measured_at": [measured(bid, top), measured(bid, alt)],
                                "winner_pct": round(p_top, 1),
                                "runner_up_pct": round(p_alt, 1),
                            }
                        )

            # Behavioral coherence gaps vs competitive cross-family or runner-up challenger (<= 12 pts behind).
            comp_xf = next(
                (c for c in cands[1:] if c["family"] != top["family"] and (top["role_score"] - c["role_score"]) <= 12.0),
                None,
            )
            comp_alt = alt if (alt and (top["role_score"] - alt["role_score"]) <= 12.0) else None
            coh_ref = comp_xf or comp_alt
            coh_gaps: List[Dict[str, Any]] = []
            if coh_ref:
                for bid, blabel in COHERENCE_BENCHES:
                    ve_pcts, m_best = get_b(bid)
                    p_top = _variant_pct(ve_pcts, m_best, top["model_id"], top["effort"])
                    p_ref = _variant_pct(ve_pcts, m_best, coh_ref["model_id"], coh_ref["effort"])
                    if p_top is not None and p_ref is not None and (p_ref - p_top) >= 12.0:
                        coh_gaps.append(
                            {
                                "benchmark": blabel,
                                "comparison": (f"{blabel} percentile rank: {measured(bid, top)} {p_top:.1f}"
                                               f" vs {measured(bid, coh_ref)} {p_ref:.1f}"),
                                "winner_pct": round(p_top, 1),
                                "challenger": f"{coh_ref['model_id']}@{coh_ref['effort']}",
                                "challenger_pct": round(p_ref, 1),
                                "gap": round(p_ref - p_top, 1),
                            }
                        )
                coh_gaps.sort(key=lambda x: x["gap"], reverse=True)
                if coh_gaps:
                    g0 = coh_gaps[0]
                    evidence_points.append(g0["comparison"])

            # Compact top candidate summaries + dossier highlights.
            top_cands_summary: List[Dict[str, Any]] = []
            seen_models: set[str] = set()
            for c in cands:
                if len(top_cands_summary) >= 3:
                    break
                if len(top_cands_summary) >= 1 and c["model_id"] in seen_models:
                    continue
                seen_models.add(c["model_id"])
                ctx = (models_meta.get(c["model_id"]) or {}).get("context") or {}
                triage_items = [
                    {
                        "title": t.get("title", ""),
                        "classification": t.get("classification", ""),
                        "verdict": t.get("verdict", ""),
                    }
                    for t in (c.get("failure_triage") or [])[:2]
                ]
                d_ev = []
                for ev in (dossiers_map.get(c["model_id"]) or {}).get("evidence") or []:
                    if ev.get("tier") == "candidate":
                        continue
                    d_ev.append(
                        {
                            "source": ev.get("source_id", ""),
                            "sentiment": ev.get("sentiment"),
                            "flags": (ev.get("caution_flags") or [])[:3],
                            "note": _clean_text(ev.get("summary", ""))[:180],
                        }
                    )
                top_cands_summary.append(
                    {
                        "model_id": c["model_id"],
                        "family": c.get("family"),
                        "effort": c["effort"],
                        "role_score": round(float(c["role_score"]), 1),
                        "coverage_pct": round(float(c["coverage_pct"]), 1),
                        "direct_coverage_pct": c.get("direct_coverage_pct"),
                        "inferred_coverage_pct": c.get("inferred_coverage_pct"),
                        "inferred_from": c.get("inferred_from", {}),
                        "effective_cost": _fmt_cost(c.get("effective_cents_per_turn")),
                        "minutes_per_turn": c.get("minutes_per_turn"),
                        "output_tok_s": c.get("output_tok_s"),
                        "tool_error_pct": c.get("tool_error_pct"),
                        "auto_compact_at": ctx.get("auto_compact_at"),
                        "cliff_note": _clean_text(ctx.get("cliff_note", ""))[:140],
                        "failure_triage": triage_items,
                        "dossier_notes": d_ev[:2],
                    }
                )

            if top.get("failure_triage"):
                t0 = top["failure_triage"][0]
                evidence_points.append(
                    f"Failure triage: {t0['title']} [{t0['classification']} -> {str(t0.get('verdict', '')).replace('_', ' ')}]"
                )
            if alt and top.get("minutes_per_turn") and alt.get("minutes_per_turn"):
                evidence_points.append(
                    f"Turn latency: {top['model_id']}@{top['effort']} {_fmt_time(top['minutes_per_turn'])} vs {alt['model_id']}@{alt['effort']} {_fmt_time(alt['minutes_per_turn'])}"
                )

            packet: Dict[str, Any] = {
                "lens": lens_name,
                "lens_label": lens_label,
                "lens_mode": lens_mode,
                "role": role_name,
                "role_summary": (roles_meta.get(role_name) or {}).get("summary", ""),
                "cross_family_preferred": bool((roles_meta.get(role_name) or {}).get("cross_family")),
                "winner": f"{top['model_id']}@{top['effort']}",
                "hysteresis_hold": bool(rdata.get("hysteresis_hold")),
                "top_candidates": top_cands_summary,
                "top_benchmark_edges": top_edges,
                "runner_up_edges": runner_up_edges,
                "coherence_gaps": coh_gaps[:2],
            }
            ckey = f"{lens_name}:{role_name}"
            hval = _packet_hash(packet)
            cached = entries.get(ckey)

            if (
                not force_refresh
                and isinstance(cached, dict)
                and cached.get("input_hash") == hval
                and _matches_winner(cached, packet["winner"])
            ):
                rdata["interpretation"] = {
                    "summary": _clean_text(cached["summary"]),
                    "why_won": _clean_text(cached.get("why_won", "")),
                    "catch": _clean_text(cached.get("catch", "")),
                    "when_to_switch": _clean_text(cached.get("when_to_switch", "")),
                    "evidence_points": evidence_points[:5],
                    "author": str(cached.get("author") or "llm"),
                }
            else:
                jobs.append((ckey, hval, lens_name, rdata, packet, evidence_points[:5]))

    if jobs:
        cache_dirty = False
        if llm_enabled:
            caller = llm_caller or call_analyst_llm

            def _run_one(item: Tuple[str, str, str, Dict[str, Any], Dict[str, Any], List[str]]) -> Tuple[str, str, Dict[str, Any], List[str], Dict[str, Any]]:
                ckey, hval, _, rdata, packet, ev_pts = item
                try:
                    authored, author_tag = caller(packet)
                    if not _matches_winner(authored, packet["winner"]):
                        raise ValueError("Analyst note contradicts the compiled pick")
                    res = {
                        "summary": _clean_text(authored.get("summary")),
                        "why_won": _clean_text(authored.get("why_won")),
                        "catch": _clean_text(authored.get("catch")),
                        "when_to_switch": _clean_text(authored.get("when_to_switch")),
                        "author": author_tag,
                    }
                except Exception:
                    res = _fallback_insight(packet)
                return ckey, hval, rdata, ev_pts, res

            workers = max(1, min(max_workers, len(jobs)))
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                for ckey, hval, rdata, ev_pts, res in pool.map(_run_one, jobs):
                    rdata["interpretation"] = {
                        "summary": res["summary"],
                        "why_won": res["why_won"],
                        "catch": res["catch"],
                        "when_to_switch": res["when_to_switch"],
                        "evidence_points": ev_pts,
                        "author": res.get("author", "fallback"),
                    }
                    if str(res.get("author", "")).startswith("llm"):
                        entries[ckey] = {
                            "input_hash": hval,
                            "author": res["author"],
                            "summary": res["summary"],
                            "why_won": res["why_won"],
                            "catch": res["catch"],
                            "when_to_switch": res["when_to_switch"],
                        }
                        cache_dirty = True
        else:
            for _, _, _, rdata, packet, ev_pts in jobs:
                fb = _fallback_insight(packet)
                rdata["interpretation"] = {
                    "summary": fb["summary"],
                    "why_won": fb["why_won"],
                    "catch": fb["catch"],
                    "when_to_switch": fb["when_to_switch"],
                    "evidence_points": ev_pts,
                    "author": fb["author"],
                }

        if cache_dirty and cache_path is not None:
            _save_cache(cache_path, cache)

    return lineup
