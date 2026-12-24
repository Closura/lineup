"""Deterministic failure-mode triage & mitigability evaluator.

Evaluates each compiled candidate's quantitative benchmark telemetry, context cliff
metadata, tool-error rate, and cited qualitative caution flags against
`config/failure-modes.yaml`, attaching structured `failure_triage` records so
consumers know *why* a failure mode exists, whether it is intrinsic or mitigable
(in harness, prompt, or routing), and whether mitigating is worth it versus
switching to a runner-up model.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


def _best_benchmark_values(snapshot: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Return {benchmark_id: {model_id: best_value}} across the snapshot."""
    bmap = {b["id"]: b for b in snapshot.get("benchmarks") or []}
    vmap = {v["id"]: v.get("modelId") for v in snapshot.get("variants") or []}
    out: Dict[str, Dict[str, float]] = {}
    for o in snapshot.get("observations") or []:
        bid = o.get("benchmarkId")
        val = o.get("value")
        if not bid or not isinstance(val, (int, float)) or not math.isfinite(val):
            continue
        vid = o.get("variantId", "")
        mid = vmap.get(vid) or vid.split("@")[0]
        hi = bool((bmap.get(bid) or {}).get("higherIsBetter", True))
        b_dict = out.setdefault(bid, {})
        if mid not in b_dict or (hi and val > b_dict[mid]) or (not hi and val < b_dict[mid]):
            b_dict[mid] = float(val)
    return out


def _cmp_threshold(val: float, op: str, target: float) -> bool:
    if op == "gt":
        return val > target
    if op == "gte":
        return val >= target
    if op == "lt":
        return val < target
    if op == "lte":
        return val <= target
    return False


def match_candidate_failure_modes(
    *,
    role_name: str,
    candidate: Dict[str, Any],
    model_meta: Dict[str, Any],
    failure_modes_cfg: Dict[str, Any],
    bench_values: Dict[str, Dict[str, float]],
) -> List[Dict[str, Any]]:
    """Evaluate all configured failure modes against one (role, candidate) entry."""
    mid = candidate["model_id"]
    flags_lower = [str(f).lower() for f in (candidate.get("caution_flags") or [])]
    tool_err = candidate.get("tool_error_pct")
    ctx = model_meta.get("context") or {}
    banned_efforts = model_meta.get("banned_efforts") or []

    matched: List[Dict[str, Any]] = []
    for fm in failure_modes_cfg.get("failure_modes") or []:
        triggers = fm.get("triggers") or {}
        role_filter = triggers.get("roles")
        if role_filter and role_name not in role_filter:
            continue

        reasons: List[str] = []

        # 1. Qualitative caution flag substring match
        for pat in triggers.get("caution_flag_patterns") or []:
            pl = str(pat).lower()
            if any(pl in fl for fl in flags_lower):
                reasons.append(f"caution_flag:{pat}")

        # 2. Explicit model_id match (scoped to role_filter when configured)
        if mid in (triggers.get("model_ids") or []):
            reasons.append(f"model_profile:{mid}")

        # 3. Quantitative benchmark thresholds
        for th in triggers.get("benchmark_thresholds") or []:
            bid = th["benchmark"]
            op = th["op"]
            target = float(th["value"])
            val = (bench_values.get(bid) or {}).get(mid)
            if val is not None and _cmp_threshold(val, op, target):
                reasons.append(f"{bid}={val:.1f} ({op} {target:g})")

        # 4. Tool error rate threshold
        te_gt = triggers.get("tool_error_pct_gt")
        if te_gt is not None and isinstance(tool_err, (int, float)) and tool_err > float(te_gt):
            reasons.append(f"tool_error_pct={tool_err:.2f}% (>{float(te_gt):g}%)")

        # 5. Context price cliff metadata
        if triggers.get("has_context_cliff") and ctx.get("cliff_tokens") is not None:
            reasons.append(f"context_cliff={int(ctx['cliff_tokens']) // 1000}k")

        # 6. Banned efforts metadata (only flag overthinking when a high/xhigh/max effort is banned)
        if triggers.get("has_banned_efforts") and banned_efforts:
            reasons.append(f"banned_efforts={','.join(str(e) for e in banned_efforts)}")
        if triggers.get("high_effort_banned"):
            hi_banned = [str(e) for e in banned_efforts if str(e) in {"high", "xhigh", "max"}]
            if hi_banned:
                reasons.append(f"high_effort_banned={','.join(hi_banned)}")

        if reasons:
            matched.append(
                {
                    "id": fm["id"],
                    "title": fm["title"],
                    "classification": fm["classification"],
                    "verdict": fm["verdict"],
                    "worth_mitigating": fm["worth_mitigating"],
                    "matched_by": reasons[:4],
                }
            )
    return matched


def attach_failure_triage(
    lineup: Dict[str, Any],
    snapshot: Dict[str, Any],
    failure_modes_cfg: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Attach `failure_triage` arrays onto candidates in-place across all lenses & roles."""
    if not failure_modes_cfg or not (failure_modes_cfg.get("failure_modes") or []):
        return lineup
    bench_values = _best_benchmark_values(snapshot)
    models_meta = lineup.get("models") or {}

    for lens_data in (lineup.get("lenses") or {}).values():
        for role_name, rdata in (lens_data.get("roles") or {}).items():
            for cand in rdata.get("candidates") or []:
                triage = match_candidate_failure_modes(
                    role_name=role_name,
                    candidate=cand,
                    model_meta=models_meta.get(cand["model_id"]) or {},
                    failure_modes_cfg=failure_modes_cfg,
                    bench_values=bench_values,
                )
                if triage:
                    cand["failure_triage"] = triage
    return lineup
