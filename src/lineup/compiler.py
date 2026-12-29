"""Deterministic multi-lens model profile compiler.

Compiles role rankings, Pareto frontiers, effort-regression bans, hysteresis holds,
multi-provider model ID + option-key maps, and quarantined new-model staging queues
from Priors snapshots + public cost lenses. Supports optional `as_of_date` slicing
so the exact same engine powers both live updates and point-in-time historical replay.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

EFFORT_RANK = {
    "none": 0,
    "minimal": 1,
    "low": 2,
    "medium": 3,
    "high": 4,
    "xhigh": 5,
    "max": 6,
}

# Conservative multipliers when a model only publishes `default` T3 turn cost/duration.
DEFAULT_EFFORT_COST_SCALE = {
    "none": 0.50,
    "minimal": 0.50,
    "low": 0.65,
    "medium": 1.00,
    "high": 1.45,
    "xhigh": 2.10,
    "max": 3.00,
}
DEFAULT_EFFORT_TIME_SCALE = {
    "none": 0.50,
    "minimal": 0.50,
    "low": 0.65,
    "medium": 1.00,
    "high": 1.35,
    "xhigh": 1.75,
    "max": 2.40,
}


def merge_local_eval_overlays(snapshot: Dict[str, Any], evals_dir: Path) -> Dict[str, Any]:
    """Merge Priors-compatible first-party eval JSON files from `data/evals/` into a snapshot copy."""
    if not evals_dir.exists():
        return snapshot
    files = sorted(evals_dir.glob("*.json"))
    if not files:
        return snapshot
    benchmarks = list(snapshot.get("benchmarks") or [])
    variants = list(snapshot.get("variants") or [])
    observations = list(snapshot.get("observations") or [])
    seen_b = {b.get("id") for b in benchmarks}
    seen_v = {v.get("id") for v in variants}
    obs_idx = {(o.get("benchmarkId"), o.get("variantId")): i for i, o in enumerate(observations)}

    for p in files:
        try:
            overlay = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(overlay, dict):
            continue
        for b in overlay.get("benchmarks") or []:
            if isinstance(b, dict) and b.get("id") and b["id"] not in seen_b:
                benchmarks.append(b)
                seen_b.add(b["id"])
        for v in overlay.get("variants") or []:
            if isinstance(v, dict) and v.get("id") and v["id"] not in seen_v:
                variants.append(v)
                seen_v.add(v["id"])
        for o in overlay.get("observations") or []:
            if not isinstance(o, dict) or not o.get("benchmarkId") or not o.get("variantId"):
                continue
            key = (o["benchmarkId"], o["variantId"])
            if key in obs_idx:
                observations[obs_idx[key]] = o
            else:
                obs_idx[key] = len(observations)
                observations.append(o)

    merged = dict(snapshot)
    merged["benchmarks"] = benchmarks
    merged["variants"] = variants
    merged["observations"] = observations
    return merged


def index_snapshot(snapshot: Dict[str, Any], as_of_date: Optional[str] = None) -> Dict[str, Any]:
    """Index snapshot structures, optionally slicing strictly to models released <= as_of_date."""
    raw_models = snapshot.get("models") or []
    if as_of_date:
        models = {
            m["id"]: m
            for m in raw_models
            if not m.get("releaseDate") or str(m["releaseDate"]) <= as_of_date
        }
    else:
        models = {m["id"]: m for m in raw_models}

    labs = {l["id"]: l["name"] for l in snapshot.get("labs") or []}
    benchmarks = {b["id"]: b for b in snapshot.get("benchmarks") or []}

    var_model: Dict[str, str] = {}
    var_effort: Dict[str, str] = {}
    model_efforts: Dict[str, set[str]] = defaultdict(set)
    for v in snapshot.get("variants") or []:
        mid = v["modelId"]
        if mid not in models:
            continue
        var_model[v["id"]] = mid
        eff = v.get("effort", "default")
        var_effort[v["id"]] = eff
        model_efforts[mid].add(eff)

    obs_by_b: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in snapshot.get("observations") or []:
        vid = o["variantId"]
        mid = var_model.get(vid, vid.split("@")[0])
        if mid not in models:
            continue
        obs_by_b[o["benchmarkId"]].append(o)

    return {
        "date": as_of_date or snapshot.get("date") or dt.date.today().isoformat(),
        "models": models,
        "labs": labs,
        "benchmarks": benchmarks,
        "var_model": var_model,
        "var_effort": var_effort,
        "model_efforts": model_efforts,
        "obs_by_b": obs_by_b,
    }


def latest_aa_index_ids(idx: Dict[str, Any]) -> List[str]:
    """Return aa-intelligence-index-* IDs sorted newest-version first."""
    candidates = [bid for bid in idx["benchmarks"] if bid.startswith("aa-intelligence-index-")]

    def _ver_key(bid: str) -> Tuple[int, ...]:
        nums = [int(x) for x in re.findall(r"\d+", bid)]
        return tuple(nums) if nums else (0,)

    return sorted(candidates, key=_ver_key, reverse=True)


def benchmark_percentiles(
    idx: Dict[str, Any],
    bid: str,
    *,
    configurations: Optional[Dict[Tuple[str, str], dict]] = None,
    unspecified: Optional[set[Tuple[str, str]]] = None,
) -> Tuple[Dict[Tuple[str, str], float], Dict[str, Tuple[float, str]]]:
    bmeta = idx["benchmarks"].get(bid) or {}
    hi = bool(bmeta.get("higherIsBetter", True))
    by_ve: Dict[Tuple[str, str], float] = {}
    by_m: Dict[str, Tuple[float, str]] = {}
    for o in idx["obs_by_b"].get(bid, []):
        val = o.get("value")
        if not isinstance(val, (int, float)) or not math.isfinite(val):
            continue
        vid = o["variantId"]
        mid = idx["var_model"].get(vid, vid.split("@")[0])
        eff = idx["var_effort"].get(vid, vid.split("@")[1] if "@" in vid else "default")
        if (mid, eff) not in by_ve:
            by_ve[(mid, eff)] = float(val)
            if unspecified is not None and (
                eff == "unknown" or "effort unspecified" in str(o.get("note", "")).lower()
            ):
                unspecified.add((mid, eff))
            if configurations is not None and isinstance(o.get("configuration"), dict):
                configurations[(mid, eff)] = o["configuration"]
        if mid not in by_m or (hi and val > by_m[mid][0]) or (not hi and val < by_m[mid][0]):
            by_m[mid] = (float(val), eff)

    ranked = sorted(by_ve.items(), key=lambda item: item[1], reverse=hi)
    n = len(ranked)
    pcts: Dict[Tuple[str, str], float] = {}
    for pos, (key, value) in enumerate(ranked):
        # Candidate boards can publish tied ranks. Preserve existing Priors scoring.
        if pos and bmeta.get("sharedRanks") and value == ranked[pos - 1][1]:
            pcts[key] = pcts[ranked[pos - 1][0]]
        else:
            pcts[key] = 100.0 * (1.0 - pos / max(n - 1, 1)) if n > 1 else 100.0
    return pcts, by_m


def detect_effort_regressions(
    idx: Dict[str, Any],
    benchmark_ids: Iterable[str],
    drop_threshold: float = 2.0,
    elo_threshold: float = 20.0,
) -> set[Tuple[str, str]]:
    """Flag higher-effort variants that score meaningfully worse than a lower effort on the same model."""
    regressed: set[Tuple[str, str]] = set()
    for bid in benchmark_ids:
        bmeta = idx["benchmarks"].get(bid) or {}
        hi = bool(bmeta.get("higherIsBetter", True))
        unit = bmeta.get("unit", "")
        thresh = elo_threshold if unit == "elo" else drop_threshold
        per_model: Dict[str, Dict[str, float]] = defaultdict(dict)
        for o in idx["obs_by_b"].get(bid, []):
            val = o.get("value")
            if not isinstance(val, (int, float)) or not math.isfinite(val):
                continue
            vid = o["variantId"]
            mid = idx["var_model"].get(vid, vid.split("@")[0])
            eff = idx["var_effort"].get(vid, "default")
            if eff in EFFORT_RANK and eff not in per_model[mid]:
                per_model[mid][eff] = float(val)
        for mid, emap in per_model.items():
            ordered = sorted(emap.items(), key=lambda x: EFFORT_RANK[x[0]])
            if not ordered:
                continue
            best_so_far = ordered[0][1]
            for e_cur, v_cur in ordered[1:]:
                drop = (best_so_far - v_cur) if hi else (v_cur - best_so_far)
                if drop >= thresh:
                    regressed.add((mid, e_cur))
                if (hi and v_cur > best_so_far) or (not hi and v_cur < best_so_far):
                    best_so_far = v_cur
    return regressed


def extract_priors_subscription_multipliers(idx: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Derive live subscription subsidy multiples directly from Priors `subscription-token-price`."""
    derived: Dict[str, Dict[str, Any]] = {}
    for o in idx["obs_by_b"].get("subscription-token-price", []):
        vid = o["variantId"]
        mid = idx["var_model"].get(vid, vid.split("@")[0])
        details = o.get("details") or {}
        sub_val = o.get("value")
        fee = details.get("feeUsd")
        plan = str(details.get("plan") or "")

        if fee == 0 or sub_val == 0:
            derived[mid] = {"free": True, "subsidy_multiple": 0.0, "plan": plan or "Free Tier ($0)"}
            continue

        lp = details.get("listPrice") or {}
        mix = details.get("mix") or {}
        list_blended = (
            float(lp.get("cached") or 0.0) * float(mix.get("cache") or 0.0)
            + float(lp.get("input") or 0.0) * float(mix.get("input") or 0.0)
            + float(lp.get("input") or 0.0) * 1.25 * float(mix.get("cacheWrite") or 0.0)
            + float(lp.get("output") or 0.0) * float(mix.get("output") or 0.0)
        )
        if isinstance(sub_val, (int, float)) and sub_val > 0 and list_blended > 0:
            derived[mid] = {
                "free": False,
                "subsidy_multiple": round(list_blended / float(sub_val), 2),
                "plan": plan,
            }
    return derived


def filter_composite_effort_regressions(
    model_candidates: Sequence[Dict[str, Any]],
    drop_threshold: float = 2.0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Drop higher allowed efforts of the same model whose composite role_score regresses."""
    ordered = sorted(model_candidates, key=lambda c: EFFORT_RANK.get(c["effort"], 3))
    if not ordered:
        return [], 0
    kept = [ordered[0]]
    best = ordered[0]["role_score"]
    dropped = 0
    for cand in ordered[1:]:
        if (best - cand["role_score"]) >= drop_threshold:
            dropped += 1
            continue
        kept.append(cand)
        if cand["role_score"] > best:
            best = cand["role_score"]
    return kept, dropped


def effective_cents_for_lens(
    model_id: str,
    model_spec: Dict[str, Any],
    api_usd: Optional[float],
    lens_spec: Dict[str, Any],
    priors_sub_multipliers: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[bool, Optional[float]]:
    """Return (eligible_for_lens, effective_cents_per_turn)."""
    mode = lens_spec.get("mode", "api_raw")
    mults = lens_spec.get("multipliers") or {}
    cfg_spec = mults.get(model_id) or {}
    priors_spec = (priors_sub_multipliers or {}).get(model_id)
    prefer_cfg = bool(lens_spec.get("prefer_config_multipliers", False))

    is_free_tier = bool(
        model_spec.get("free_tier_available")
        or cfg_spec.get("free")
        or cfg_spec.get("free_tier_available")
        or (priors_spec and priors_spec.get("free"))
    )

    if mode == "free_only":
        return (True, 0.0) if is_free_tier else (False, None)
    if mode in ("api_raw", "cost_blind", "speed_first"):
        if api_usd is None:
            return (True, None)
        return (True, round(api_usd * 100.0, 4))
    if mode == "subscription_multipliers":
        # Live Priors subscription-token-price takes precedence unless lens explicitly prefers config overrides.
        active_spec = cfg_spec if (prefer_cfg and cfg_spec) else (priors_spec if priors_spec is not None else cfg_spec)
        if active_spec.get("free"):
            return (True, 0.0)
        if api_usd is None:
            # Never fake $0.00 in subscription mode just because a rate-limited free tier exists.
            return (True, None)
        mult = float(active_spec.get("subsidy_multiple") or 0.0)
        if mult > 0:
            return (True, round((api_usd / mult) * 100.0, 4))
        return (True, round(api_usd * 100.0, 4))
    return (True, round(api_usd * 100.0, 4) if api_usd is not None else None)


def filter_pareto_dominated(
    candidates: Sequence[Dict[str, Any]],
    cost_tolerance_pct: float = 2.0,
    *,
    by_family: bool = False,
) -> List[Dict[str, Any]]:
    tol = 1.0 + (cost_tolerance_pct / 100.0)
    groups: List[Sequence[Dict[str, Any]]]
    if by_family:
        by_fam: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for cand in candidates:
            by_fam[str(cand.get("family") or cand.get("model_id") or "")].append(cand)
        groups = list(by_fam.values())
    else:
        groups = [candidates]

    kept: List[Dict[str, Any]] = []
    for group in groups:
        for cand in group:
            c_cost = cand.get("effective_cents_per_turn")
            c_score = cand["role_score"]
            dominated = False
            if c_cost is not None:
                for other in group:
                    if other is cand:
                        continue
                    o_cost = other.get("effective_cents_per_turn")
                    if o_cost is None:
                        continue
                    if (other["role_score"] > c_score and o_cost <= c_cost * tol) or (
                        other["role_score"] == c_score and o_cost < c_cost
                    ):
                        dominated = True
                        break
            if not dominated:
                kept.append(dict(cand))
    return kept


def filter_time_pareto_dominated(
    candidates: Sequence[Dict[str, Any]],
    time_tolerance_pct: float = 2.0,
    *,
    by_family: bool = True,
) -> List[Dict[str, Any]]:
    """Drop candidates that are both slower and lower-scoring than another candidate."""
    tol = 1.0 + (time_tolerance_pct / 100.0)
    groups: List[Sequence[Dict[str, Any]]]
    if by_family:
        by_fam: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for cand in candidates:
            by_fam[str(cand.get("family") or cand.get("model_id") or "")].append(cand)
        groups = list(by_fam.values())
    else:
        groups = [candidates]

    kept: List[Dict[str, Any]] = []
    for group in groups:
        for cand in group:
            c_time = cand.get("minutes_per_turn")
            c_score = cand["role_score"]
            dominated = False
            if c_time is not None:
                for other in group:
                    if other is cand:
                        continue
                    o_time = other.get("minutes_per_turn")
                    if o_time is None:
                        continue
                    if (other["role_score"] > c_score and o_time <= c_time * tol) or (
                        other["role_score"] == c_score and o_time < c_time
                    ):
                        dominated = True
                        break
            if not dominated:
                kept.append(dict(cand))
    return kept


def should_displace_incumbent(
    incumbent: Dict[str, Any],
    challenger: Dict[str, Any],
    min_score_gain: float,
    min_cost_reduction_pct: float,
) -> bool:
    if (challenger["role_score"] - incumbent["role_score"]) >= min_score_gain:
        return True
    i_cost = incumbent.get("effective_cents_per_turn")
    c_cost = challenger.get("effective_cents_per_turn")
    if i_cost and c_cost is not None and challenger["role_score"] >= incumbent["role_score"]:
        reduction_pct = ((i_cost - c_cost) / i_cost) * 100.0
        if reduction_pct >= min_cost_reduction_pct:
            return True
    return False


def _is_blacklisted(model_id: str, patterns: Sequence[Dict[str, str]]) -> bool:
    for p in patterns:
        if fnmatch.fnmatch(model_id, p["pattern"]):
            return True
    return False


def compile_lineup(
    snapshot: Dict[str, Any],
    roles_cfg: Dict[str, Any],
    models_cfg: Dict[str, Any],
    lenses_cfg: Dict[str, Any],
    overrides_cfg: Dict[str, Any],
    *,
    previous_lineup: Optional[Dict[str, Any]] = None,
    as_of_date: Optional[str] = None,
    channel: str = "auto-recommended",
    snapshot_source: str = "https://raw.githubusercontent.com/adamholter/priors/data-live/data/snapshots/latest.json.gz",
    top_k: int = 12,
) -> Dict[str, Any]:
    idx = index_snapshot(snapshot, as_of_date=as_of_date)
    gates = roles_cfg.get("global_gates") or {}
    min_cov = float(gates.get("min_measured_coverage", 0.50))
    pareto_tol = float(gates.get("pareto_tolerance_pct", 2.0))
    ban_reg = bool(gates.get("ban_effort_regressions", True))
    drop_th = float(gates.get("effort_regression_drop_threshold", 2.0))
    elo_th = float(gates.get("effort_regression_elo_threshold", 20.0))
    hyst = gates.get("hysteresis") or {}
    min_gain = float(hyst.get("min_score_gain_to_swap", 2.0))
    min_cut = float(hyst.get("min_cost_reduction_pct_to_swap", 20.0))
    blacklist = overrides_cfg.get("blacklist_patterns") or []

    # Extract real-world T3/Slopalytics turn cost & duration telemetry.
    t3_api_cost: Dict[Tuple[str, str], float] = {}
    t3_minutes: Dict[Tuple[str, str], float] = {}
    for o in idx["obs_by_b"].get("t3-turn-time", []):
        vid = o["variantId"]
        mid = idx["var_model"].get(vid, vid.split("@")[0])
        eff = idx["var_effort"].get(vid, "default")
        if o.get("costUsd") is not None:
            t3_api_cost[(mid, eff)] = float(o["costUsd"])
        dur = o.get("durationSec")
        if isinstance(dur, (int, float)) and dur > 0:
            t3_minutes[(mid, eff)] = round(float(dur) / 60.0, 2)
    for o in idx["obs_by_b"].get("t3-cost-per-turn", []):
        vid = o["variantId"]
        mid = idx["var_model"].get(vid, vid.split("@")[0])
        eff = idx["var_effort"].get(vid, "default")
        if (mid, eff) not in t3_api_cost and isinstance(o.get("value"), (int, float)):
            t3_api_cost[(mid, eff)] = float(o["value"])
    for o in idx["obs_by_b"].get("t3-minutes-per-turn", []):
        vid = o["variantId"]
        mid = idx["var_model"].get(vid, vid.split("@")[0])
        eff = idx["var_effort"].get(vid, "default")
        if (mid, eff) not in t3_minutes and isinstance(o.get("value"), (int, float)):
            t3_minutes[(mid, eff)] = round(float(o["value"]), 2)

    _, tool_err_by_m = benchmark_percentiles(idx, "openrouter-tool-errors")
    _, tok_speed_by_m = benchmark_percentiles(idx, "aa-output-speed")
    _, ttft_by_m = benchmark_percentiles(idx, "aa-ttft")
    priors_sub_mults = extract_priors_subscription_multipliers(idx)
    aa_maps = [benchmark_percentiles(idx, bid)[1] for bid in latest_aa_index_ids(idx)]

    bench_cache: Dict[
        str, Tuple[Dict[Tuple[str, str], float], Dict[str, Tuple[float, str]], Dict[str, set[str]]]
    ] = {}

    configurations: Dict[str, dict] = defaultdict(dict)
    unspecified: Dict[str, set] = defaultdict(set)

    def get_bench(bid: str):
        if bid not in bench_cache:
            ve_pcts, m_best = benchmark_percentiles(
                idx, bid, configurations=configurations[bid], unspecified=unspecified[bid]
            )
            m_effs: Dict[str, set[str]] = defaultdict(set)
            for m_key, e_key in ve_pcts:
                m_effs[m_key].add(e_key)
            bench_cache[bid] = (ve_pcts, m_best, m_effs)
        return bench_cache[bid]

    model_map = models_cfg.get("models") or {}
    compiled_lenses: Dict[str, Any] = {}

    for lens_name, lens_spec in (lenses_cfg.get("lenses") or {}).items():
        compiled_roles: Dict[str, Any] = {}
        prev_roles = (((previous_lineup or {}).get("lenses") or {}).get(lens_name) or {}).get("roles") or {}

        for role_name, rspec in (roles_cfg.get("roles") or {}).items():
            if rspec.get("shadow_only"):
                compiled_roles[role_name] = {
                    "layer": rspec["layer"], "summary": rspec["summary"], "shadow_only": True,
                    "hysteresis_hold": False, "incumbent_present": False, "rejected_count": 0,
                    "candidates": [],
                }
                continue
            weights: Dict[str, float] = {k: float(v) for k, v in (rspec.get("weights") or {}).items()}
            tot_w = sum(weights.values())
            is_cost_blind = lens_spec.get("mode") == "cost_blind"
            is_speed_first = lens_spec.get("mode") == "speed_first"
            max_cents = (
                None
                if (is_cost_blind or is_speed_first)
                else (rspec.get("max_effective_cents_per_turn") or {}).get(lens_name)
            )
            if is_cost_blind:
                max_min = None
            elif is_speed_first:
                max_min = rspec.get("fast_max_minutes_per_turn", min(float(rspec.get("max_minutes_per_turn") or 4.0), 4.0))
            else:
                max_min = rspec.get("max_minutes_per_turn")
            max_te = rspec.get("max_tool_error_pct")

            scored: List[Dict[str, Any]] = []
            rejected_count = 0

            for mid, mspec in model_map.items():
                if mid not in idx["models"] or _is_blacklisted(mid, blacklist):
                    continue
                banned_effs = set(mspec.get("banned_efforts") or [])
                te_val = tool_err_by_m[mid][0] if mid in tool_err_by_m else None
                known_effs = idx["model_efforts"].get(mid, set())
                model_scored: List[Dict[str, Any]] = []
                workflow = (roles_cfg.get("design_workflows") or {}).get(mid) if role_name in (
                    "design", "design-web", "design-creative"
                ) else None

                for eff in mspec.get("allowed_efforts") or []:
                    if eff in banned_effs:
                        rejected_count += 1
                        continue
                    if not known_effs or (eff not in known_effs and "default" not in known_effs):
                        rejected_count += 1
                        continue
                    if max_te is not None and te_val is not None and te_val > float(max_te):
                        rejected_count += 1
                        continue

                    api_c = t3_api_cost.get((mid, eff))
                    if api_c is None and (mid, "default") in t3_api_cost:
                        api_c = round(
                            t3_api_cost[(mid, "default")] * DEFAULT_EFFORT_COST_SCALE.get(eff, 1.0),
                            4,
                        )
                    eligible, eff_cents = effective_cents_for_lens(
                        mid, mspec, api_c, lens_spec, priors_sub_mults
                    )
                    if not eligible:
                        rejected_count += 1
                        continue
                    # Enforce cost cap strictly when a cap is configured; unmeasured cost cannot bypass paid caps.
                    if max_cents is not None:
                        if eff_cents is None:
                            if lens_spec.get("mode") != "free_only":
                                rejected_count += 1
                                continue
                        elif eff_cents > float(max_cents):
                            rejected_count += 1
                            continue

                    mins = t3_minutes.get((mid, eff))
                    if mins is None and (mid, "default") in t3_minutes:
                        mins = round(
                            t3_minutes[(mid, "default")] * DEFAULT_EFFORT_TIME_SCALE.get(eff, 1.0),
                            2,
                        )
                    if max_min is not None:
                        if mins is None:
                            if is_speed_first:
                                rejected_count += 1
                                continue
                        elif mins > float(max_min):
                            rejected_count += 1
                            continue

                    w_sum = 0.0
                    s_sum = 0.0
                    direct = exact = 0.0
                    borrowed = {}
                    for bid, w in weights.items():
                        ve_pcts, m_best, m_effs = get_bench(bid)
                        if (mid, eff) in ve_pcts:
                            s_sum += ve_pcts[(mid, eff)] * w
                            w_sum += w
                            # Preserve Priors scoring keys while reporting only observed effort as direct.
                            if (mid, eff) in unspecified[bid]:
                                borrowed[bid] = "unknown"
                                continue
                            direct += w
                            config = configurations[bid].get((mid, eff), {})
                            if (workflow and workflow["harness"] and workflow["effort"] == eff
                                    and config.get("harness") == workflow["harness"]
                                    and config.get("skills") == workflow["recommended_skills"]
                                    and all("@" in skill for skill in config["skills"])):
                                exact += w
                        elif mid in m_best:
                            best_eff = m_best[mid][1]
                            if (mid, best_eff) in ve_pcts:
                                borrowed[bid] = "unknown" if (mid, best_eff) in unspecified[bid] else best_eff
                                eff_rank_cur = EFFORT_RANK.get(eff, 3)
                                eff_rank_best = EFFORT_RANK.get(best_eff, 3)
                                if best_eff == "unknown":
                                    score_factor = 0.97
                                elif len(m_effs.get(mid, ())) <= 1:
                                    score_factor = (
                                        1.0
                                        if eff_rank_cur == eff_rank_best
                                        else (0.97 if eff_rank_cur < eff_rank_best else 0.99)
                                    )
                                else:
                                    score_factor = 0.94 if eff_rank_cur < eff_rank_best else 0.98
                                s_sum += (ve_pcts[(mid, best_eff)] * score_factor) * w
                                w_sum += w

                    cov = w_sum / tot_w if tot_w > 0 else 0.0
                    if not w_sum or cov < min_cov:
                        rejected_count += 1
                        continue

                    role_score = round(s_sum / w_sum, 2)
                    tok_s_val = tok_speed_by_m[mid][0] if mid in tok_speed_by_m else None
                    ttft_val = ttft_by_m[mid][0] if mid in ttft_by_m else None
                    model_scored.append(
                        {
                            "model_id": mid,
                            "family": mspec["family"],
                            "effort": eff,
                            "role_score": role_score,
                            "qual_adjustment": 0.0,
                            "coverage_pct": round(cov * 100.0, 1),
                            "direct_coverage_pct": round(direct / tot_w * 100, 1),
                            "inferred_coverage_pct": round((w_sum - direct) / tot_w * 100, 1),
                            "configuration_coverage_pct": round(exact / tot_w * 100, 1) if workflow else None,
                            "inferred_from": borrowed,
                            **({"design_workflow": {
                                **workflow, "source": "whichai", "confidence": "exploratory",
                                "briefs": 1,
                            }} if workflow else {}),
                            "effective_cents_per_turn": eff_cents,
                            "api_usd_per_turn": round(api_c, 4) if api_c is not None else None,
                            "minutes_per_turn": mins,
                            "output_tok_s": round(tok_s_val, 1) if tok_s_val is not None else None,
                            "ttft_s": round(ttft_val, 2) if ttft_val is not None else None,
                            "tool_error_pct": round(te_val, 3) if te_val is not None else None,
                            "caution_flags": [],
                            "providers": mspec["providers"],
                        }
                    )

                if ban_reg and len(model_scored) > 1:
                    kept_model, dropped_reg = filter_composite_effort_regressions(model_scored, drop_th)
                    rejected_count += dropped_reg
                    scored.extend(kept_model)
                else:
                    scored.extend(model_scored)

            if is_cost_blind:
                # Cost-blind lens keeps the single highest-scoring effort per model so the
                # ladder highlights distinct best-in-class models rather than cost tiers.
                best_by_model: Dict[str, Dict[str, Any]] = {}
                for cand in scored:
                    key = cand["model_id"]
                    prev_m = best_by_model.get(key)
                    cand_rank = (
                        cand["role_score"],
                        -(cand["minutes_per_turn"] if cand["minutes_per_turn"] is not None else 9999.0),
                        -(cand["effective_cents_per_turn"] if cand["effective_cents_per_turn"] is not None else 9999.0),
                    )
                    if prev_m is None:
                        best_by_model[key] = dict(cand)
                    else:
                        prev_rank = (
                            prev_m["role_score"],
                            -(prev_m["minutes_per_turn"] if prev_m["minutes_per_turn"] is not None else 9999.0),
                            -(prev_m["effective_cents_per_turn"] if prev_m["effective_cents_per_turn"] is not None else 9999.0),
                        )
                        if cand_rank > prev_rank:
                            best_by_model[key] = dict(cand)
                frontier = sorted(
                    best_by_model.values(),
                    key=lambda r: (
                        r["role_score"],
                        -(r["minutes_per_turn"] if r["minutes_per_turn"] is not None else 9999.0),
                        -(r["effective_cents_per_turn"] if r["effective_cents_per_turn"] is not None else 9999.0),
                    ),
                    reverse=True,
                )
            elif is_speed_first:
                frontier = filter_time_pareto_dominated(scored, pareto_tol, by_family=True)
                frontier.sort(
                    key=lambda r: (
                        r["role_score"],
                        -(r["minutes_per_turn"] if r["minutes_per_turn"] is not None else 9999.0),
                        r["output_tok_s"] if r.get("output_tok_s") is not None else 0.0,
                    ),
                    reverse=True,
                )
            else:
                frontier = filter_pareto_dominated(scored, pareto_tol, by_family=True)
                frontier.sort(
                    key=lambda r: (
                        r["role_score"],
                        -(r["effective_cents_per_turn"] if r["effective_cents_per_turn"] is not None else 9999.0),
                    ),
                    reverse=True,
                )

            # Enforce hysteresis against previous incumbent if present.
            prev_cands = (prev_roles.get(role_name) or {}).get("candidates") or []
            incumbent_top = prev_cands[0] if prev_cands else None
            hysteresis_hold = False
            incumbent_present = False
            if incumbent_top and frontier:
                inc_match = next(
                    (
                        x
                        for x in scored
                        if x["model_id"] == incumbent_top["model_id"]
                        and x["effort"] == incumbent_top["effort"]
                    ),
                    None,
                )
                if inc_match:
                    if (
                        frontier[0]["model_id"] == inc_match["model_id"]
                        and frontier[0]["effort"] == inc_match["effort"]
                    ):
                        incumbent_present = True
                    elif not should_displace_incumbent(inc_match, frontier[0], min_gain, min_cut):
                        hysteresis_hold = True
                        incumbent_present = True
                        frontier = [inc_match] + [
                            x
                            for x in frontier
                            if not (x["model_id"] == inc_match["model_id"] and x["effort"] == inc_match["effort"])
                        ]

            role_entry: Dict[str, Any] = {
                "layer": rspec["layer"],
                "summary": rspec.get("summary", ""),
                "hysteresis_hold": hysteresis_hold,
                "incumbent_present": incumbent_present,
                "rejected_count": rejected_count,
                "candidates": frontier[:top_k],
            }
            if rspec.get("cross_family"):
                role_entry["cross_family"] = True
            compiled_roles[role_name] = role_entry

        compiled_lenses[lens_name] = {
            "label": lens_spec["label"],
            "mode": lens_spec["mode"],
            "roles": compiled_roles,
        }

    # Auto-stage newly released frontier models not yet curated in config/models.yaml.
    stg_cfg = gates.get("new_model_staging") or {}
    days_ago = int(stg_cfg.get("min_release_date_days_ago", 90))
    min_paid = float(stg_cfg.get("min_aa_score_paid", 42.0))
    min_free = float(stg_cfg.get("min_aa_score_free_or_open", 24.0))
    ready_cov = float(stg_cfg.get("ready_for_sort_coverage_pct", 60.0))
    ready_max_te = float(stg_cfg.get("ready_for_sort_max_tool_error_pct", 1.5))

    try:
        snap_dt = dt.date.fromisoformat(idx["date"])
    except ValueError:
        snap_dt = dt.date.today()
    cutoff_date = (snap_dt - dt.timedelta(days=days_ago)).isoformat()

    core_benchmarks = sorted(
        {bid for name, rspec in (roles_cfg.get("roles") or {}).items()
         if rspec.get("include_in_staging", not name.startswith("design-"))
         for bid in (rspec.get("weights") or {})}
    )

    staging: List[Dict[str, Any]] = []
    for mid, m in idx["models"].items():
        if mid in model_map or _is_blacklisted(mid, blacklist):
            continue
        rdate = m.get("releaseDate") or ""
        if not rdate or rdate < cutoff_date:
            continue
        aa_val: Optional[float] = None
        for amap in aa_maps:
            if mid in amap:
                aa_val = round(amap[mid][0], 2)
                break
        open_w = bool(m.get("openWeights"))
        threshold = min_free if open_w else min_paid
        if aa_val is None or aa_val < threshold:
            continue

        covered = 0
        for bid in core_benchmarks:
            _, m_best, _ = get_bench(bid)
            if mid in m_best:
                covered += 1
        cov_pct = round(100.0 * covered / max(len(core_benchmarks), 1), 1)
        te_val = round(tool_err_by_m[mid][0], 3) if mid in tool_err_by_m else None

        reasons: List[str] = []
        if cov_pct < ready_cov:
            reasons.append(f"coverage {cov_pct:.1f}% < {ready_cov:.0f}%")
        if te_val is None:
            reasons.append("tool_error unmeasured")
        elif te_val > ready_max_te:
            reasons.append(f"tool_error {te_val:.2f}% > {ready_max_te}%")

        staging.append(
            {
                "model_id": mid,
                "name": m.get("name") or mid,
                "lab": idx["labs"].get(m.get("labId", ""), m.get("labId", "")),
                "release_date": rdate,
                "open_weights": open_w,
                "aa_score": aa_val,
                "coverage_pct": cov_pct,
                "tool_error_pct": te_val,
                "status": "ready_for_sort" if not reasons else "quarantined",
                "quarantine_reasons": reasons,
            }
        )

    staging.sort(key=lambda s: (s["status"] == "ready_for_sort", s["aa_score"] or 0.0, s["release_date"]), reverse=True)

    # Emit clean public model catalog summary.
    public_models: Dict[str, Any] = {}
    for mid, mspec in model_map.items():
        entry: Dict[str, Any] = {
            "family": mspec["family"],
            "context": mspec["context"],
            "providers": mspec["providers"],
        }
        if mspec.get("free_tier_available"):
            entry["free_tier_available"] = True
        if mspec.get("banned_efforts"):
            entry["banned_efforts"] = list(mspec["banned_efforts"])
        public_models[mid] = entry

    return {
        "schema": "schemas/lineup.schema.json",
        "version": 1,
        "channel": channel,
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "snapshot_date": idx["date"],
        "snapshot_source": snapshot_source,
        "synthesis_mode": (overrides_cfg.get("synthesis_mode") or {}).get("active", "3A"),
        "blacklist_patterns": blacklist,
        "models": public_models,
        "lenses": compiled_lenses,
        "staging_candidates": staging[:25],
    }
