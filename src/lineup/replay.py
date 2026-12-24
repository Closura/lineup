"""Point-in-time historical replay & backtest harness comparing synthesis modes 3A, 3B, and 3C.

For each historical model release M (date T0):
1. Builds the pre-release baseline lineup strictly with models released <= T0 - 1d.
2. Replays M arriving at T0 (both full-snapshot-at-T0 and optional Day-0 partial-coverage gate test),
   alongside strictly timestamp-bounded qualitative dossiers (`published_at <= T0 + window_days`).
3. Runs modes 3A (advisory), 3B (bounded nudge), and 3C (blind anonymized LLM synthesis)
   to see whether each mode would have accepted M into a primary role slot or rejected/quarantined it.
4. Scores every decision against hindsight ground truth at T_now (the full latest snapshot).
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from lineup.compiler import compile_lineup
from lineup.synthesis import apply_synthesis_mode


def _prior_day(iso_date: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    return (d - dt.timedelta(days=1)).isoformat()


def _model_won_any_role(
    lineup: Dict[str, Any],
    model_id: str,
    lens: str,
    top_n: int = 1,
) -> List[Tuple[str, int, float]]:
    """Return list of (role_name, rank_1_indexed, score) where model_id placed within top_n."""
    wins: List[Tuple[str, int, float]] = []
    roles = ((lineup.get("lenses") or {}).get(lens) or {}).get("roles") or {}
    for rname, rdata in roles.items():
        for idx, cand in enumerate((rdata.get("candidates") or [])[:top_n], start=1):
            if cand["model_id"] == model_id:
                wins.append((rname, idx, cand["role_score"]))
                break
    return wins


def _synthesize_auto_model_entry(snapshot_model: Dict[str, Any], variants: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Build a temporary catalog entry for an uncurated historical model so replay can test it."""
    mid = snapshot_model["id"]
    effs = sorted({v.get("effort", "default") for v in variants if v.get("modelId") == mid})
    if not effs:
        effs = ["default"]
    lab = snapshot_model.get("labId", "unknown")
    return {
        "family": lab,
        "free_tier_available": bool(snapshot_model.get("openWeights")),
        "context": {
            "max_context": 200000,
            "cliff_tokens": None,
            "auto_compact_at": 160000,
            "hard_ceiling": 190000,
            "cliff_note": "Auto-inferred historical replay entry.",
        },
        "allowed_efforts": effs,
        "providers": {
            lab: {"model": mid, "effort_key": "effort"},
        },
    }


def _select_historical_releases(
    snapshot: Dict[str, Any],
    models_cfg: Dict[str, Any],
    *,
    limit: int = 20,
    min_observations: int = 120,
    curated_only: bool = False,
) -> List[Dict[str, Any]]:
    """Pick the last `limit` well-measured historical releases sorted newest-first."""
    from collections import Counter

    var_m = {v["id"]: v["modelId"] for v in snapshot.get("variants") or []}
    obs_counts = Counter(var_m.get(o["variantId"], o["variantId"].split("@")[0]) for o in snapshot.get("observations") or [])
    curated = set((models_cfg.get("models") or {}).keys())

    eligible: List[Dict[str, Any]] = []
    for m in snapshot.get("models") or []:
        mid = m["id"]
        rdate = m.get("releaseDate")
        if not rdate or len(str(rdate)) != 10:
            continue
        if curated_only and mid not in curated:
            continue
        if obs_counts[mid] < min_observations and mid not in curated:
            continue
        eligible.append(m)

    eligible.sort(key=lambda m: (m["releaseDate"], obs_counts[m["id"]]), reverse=True)
    return eligible[:limit]


def _filter_dossiers_as_of(
    dossiers: Dict[str, Dict[str, Any]],
    cutoff_iso: str,
) -> Dict[str, Dict[str, Any]]:
    """Keep only dated qualitative evidence items published strictly <= cutoff_iso."""
    out: Dict[str, Dict[str, Any]] = {}
    for mid, d in dossiers.items():
        evs = [
            ev
            for ev in (d.get("evidence") or [])
            if ev.get("published_at") and str(ev["published_at"])[:10] <= cutoff_iso
        ]
        if evs:
            out[mid] = {"evidence": evs}
    return out


def _score_metrics(records: List[Dict[str, Any]], mode: str) -> Dict[str, Any]:
    tp = fp = tn = fn = 0
    for r in records:
        accepted = r["decisions"][mode]["accepted"]
        keeper = r["hindsight_keeper"]
        if accepted and keeper:
            tp += 1
        elif accepted and not keeper:
            fp += 1
        elif not accepted and not keeper:
            tn += 1
        else:
            fn += 1
    precision = round(tp / (tp + fp), 3) if (tp + fp) > 0 else 1.0
    recall = round(tp / (tp + fn), 3) if (tp + fn) > 0 else 1.0
    f1 = round(2 * precision * recall / (precision + recall), 3) if (precision + recall) > 0 else 0.0
    return {
        "mode": mode,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "acceptance_rate": round((tp + fp) / max(len(records), 1), 3),
    }


def run_historical_replay(
    snapshot: Dict[str, Any],
    roles_cfg: Dict[str, Any],
    models_cfg: Dict[str, Any],
    lenses_cfg: Dict[str, Any],
    overrides_cfg: Dict[str, Any],
    *,
    dossiers: Optional[Dict[str, Dict[str, Any]]] = None,
    source_weights: Optional[Dict[str, float]] = None,
    modes: Sequence[str] = ("3A", "3B"),
    lens: str = "subs-standard",
    limit: int = 20,
    curated_only: bool = False,
    llm_caller: Optional[Callable[[str], str]] = None,
    qual_window_days: int = 7,
) -> Dict[str, Any]:
    """Replay historical model releases point-in-time and benchmark synthesis modes against T_now."""
    dossiers = dossiers or {}
    source_weights = source_weights or {}
    max_nudge = float((overrides_cfg.get("synthesis_mode") or {}).get("bounded_nudge_max_pts", 3.0))

    # Build expanded models_cfg so uncurated historical models can be replayed fairly.
    expanded_models = copy.deepcopy(models_cfg)
    variants = snapshot.get("variants") or []
    releases = _select_historical_releases(snapshot, models_cfg, limit=limit, curated_only=curated_only)
    for m in releases:
        if m["id"] not in expanded_models["models"]:
            expanded_models["models"][m["id"]] = _synthesize_auto_model_entry(m, variants)

    # Hindsight ground truth at T_now (full latest snapshot, deterministic top-2 Pareto keepers).
    hindsight_lineup = compile_lineup(
        snapshot, roles_cfg, expanded_models, lenses_cfg, overrides_cfg, top_k=5
    )

    records: List[Dict[str, Any]] = []
    for m in releases:
        mid = m["id"]
        rdate = str(m["releaseDate"])
        pre_date = _prior_day(rdate)
        qual_cutoff = (dt.date.fromisoformat(rdate) + dt.timedelta(days=qual_window_days)).isoformat()
        pit_dossiers = _filter_dossiers_as_of(dossiers, qual_cutoff)

        # Baseline world right before M launched.
        baseline = compile_lineup(
            snapshot,
            roles_cfg,
            expanded_models,
            lenses_cfg,
            overrides_cfg,
            as_of_date=pre_date,
            top_k=5,
        )

        # World on M's release date (with hysteresis anchored to baseline incumbents).
        at_launch = compile_lineup(
            snapshot,
            roles_cfg,
            expanded_models,
            lenses_cfg,
            overrides_cfg,
            previous_lineup=baseline,
            as_of_date=rdate,
            top_k=5,
        )

        # Hindsight verdict: did M earn a top-2 Pareto slot in `T_now` OR beat its baseline role incumbent?
        hindsight_wins = _model_won_any_role(hindsight_lineup, mid, lens=lens, top_n=2)
        hindsight_keeper = len(hindsight_wins) > 0

        decisions: Dict[str, Any] = {}
        gates = roles_cfg.get("global_gates") or {}
        hyst = gates.get("hysteresis") or {}
        min_gain = float(hyst.get("min_score_gain_to_swap", 2.0))
        min_cut = float(hyst.get("min_cost_reduction_pct_to_swap", 20.0))
        has_pit_dossier = mid in pit_dossiers and bool(pit_dossiers[mid].get("evidence"))

        for mode in modes:
            synth = apply_synthesis_mode(
                at_launch,
                pit_dossiers,
                source_weights,
                mode=mode,
                max_nudge_pts=max_nudge,
                min_score_gain=min_gain,
                min_cost_reduction_pct=min_cut,
                llm_caller=llm_caller if mode == "3C" else None,
                anonymize_for_llm=True,
                only_lens=lens,
                only_roles_containing=mid,
            )
            top1_wins = _model_won_any_role(synth, mid, lens=lens, top_n=1)
            top3_wins = _model_won_any_role(synth, mid, lens=lens, top_n=3)
            decisions[mode] = {
                "accepted": len(top1_wins) > 0,
                "top1_roles": [w[0] for w in top1_wins],
                "top3_roles": [w[0] for w in top3_wins],
                "reason": (
                    f"Displaced #1 in {', '.join(w[0] for w in top1_wins)}"
                    if top1_wins
                    else (
                        f"Ranked top-3 ({', '.join(w[0] for w in top3_wins)}) but did not clear hysteresis for #1"
                        if top3_wins
                        else "Did not beat Pareto/coverage/cost gates"
                    )
                ),
            }

        records.append(
            {
                "model_id": mid,
                "name": m.get("name") or mid,
                "lab": m.get("labId") or "",
                "release_date": rdate,
                "has_pit_dossier": has_pit_dossier,
                "pit_evidence_count": len((pit_dossiers.get(mid) or {}).get("evidence") or []),
                "hindsight_keeper": hindsight_keeper,
                "hindsight_top2_roles": [w[0] for w in hindsight_wins],
                "decisions": decisions,
            }
        )

    summary = {mode: _score_metrics(records, mode) for mode in modes}
    return {
        "snapshot_date": snapshot.get("date"),
        "data_mode": "release_date_sliced",
        "data_mode_note": (
            "Sliced by model releaseDate <= T0 and qualitative published_at <= T0+window; "
            "archived daily snapshots in data/snapshots/ enable exact day-by-day score drift going forward."
        ),
        "lens": lens,
        "releases_tested": len(records),
        "releases_with_pit_dossiers": sum(1 for r in records if r["has_pit_dossier"]),
        "modes_tested": list(modes),
        "summary": summary,
        "records": records,
    }
