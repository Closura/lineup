"""Read-only comparison of design weights on dated snapshots."""
from __future__ import annotations

from datetime import date
from itertools import combinations
import math
from statistics import correlation

from lineup.compiler import EFFORT_RANK, benchmark_percentiles, compile_lineup, index_snapshot


def validate_experiment(experiment, roles, sources):
    date.fromisoformat(experiment["observed_at"])
    candidates = {s["id"] for s in sources["tiers"]["candidate"]["quantitative"]}
    boards = experiment["boards"]
    allowed = set(boards)
    for name, spec in roles["roles"].items():
        if not spec.get("shadow_only") and candidates.intersection(spec["weights"]):
            raise ValueError(f"Candidate board in live role {name}")
        if name == "design" or name.startswith("design-"):
            allowed.update(spec["weights"])
    for bid, board in boards.items():
        if bid not in candidates or board["metric"] not in {
            "elo", "rank", "overall_rubric", "layered_reconstruction"
        }:
            raise ValueError(f"Unknown candidate board or metric for {bid}")
        if len(board["values"]) < 2:
            raise ValueError(f"Too few observations for {bid}")
        for key, value in board["values"].items():
            mid, _, effort = key.partition("@")
            if not mid or (effort and effort not in EFFORT_RANK) or not math.isfinite(value):
                raise ValueError(f"Invalid observation for {bid}/{key}")
    for name, weights in experiment["weights"].items():
        if name not in roles["roles"] or not (name == "design" or name.startswith("design-")):
            raise ValueError(f"Unknown design role {name}")
        if set(weights) - allowed or sum(weights.values()) != 100 or min(weights.values()) <= 0:
            raise ValueError(f"Invalid design weights for {name}")


def _with_boards(snapshot, experiment):
    """Do not extend the variant registry. A board cannot unlock a new effort."""
    benchmarks = list(snapshot["benchmarks"])
    observations = list(snapshot["observations"])
    for bid, board in experiment["boards"].items():
        if any(b["id"] == bid for b in benchmarks):
            raise ValueError(f"Candidate ID already in snapshot: {bid}")
        benchmarks.append({"id": bid, "higherIsBetter": board["metric"] != "rank", "sharedRanks": True})
        for key, value in board["values"].items():
            observations.append({
                "benchmarkId": bid, "variantId": key if "@" in key else key + "@unknown",
                "value": value, "observedAt": experiment["observed_at"],
            })
    return {**snapshot, "benchmarks": benchmarks, "observations": observations}


def _overlap(snapshot, bids):
    idx = index_snapshot(snapshot)
    ranks = {}
    for bid in sorted(bids):
        pcts, best = benchmark_percentiles(idx, bid)
        ranks[bid] = {m: pcts[m, effort] for m, (_, effort) in best.items()}
    result = []
    for left, right in combinations(ranks, 2):
        common = sorted(ranks[left].keys() & ranks[right].keys())
        x, y = ([ranks[b][mid] for mid in common] for b in (left, right))
        corr = None
        if len(common) >= 3 and len(set(x)) > 1 and len(set(y)) > 1:
            corr = round(correlation(x, y), 3)
        result.append({"boards": [left, right], "shared_models": len(common),
                       "percentile_correlation": corr})
    return result


def compare_design(snapshot, experiment, roles, models, lenses, overrides):
    when = date.fromisoformat(snapshot["date"])
    if when < date.fromisoformat(experiment["observed_at"]):
        return {"date": str(when), "skipped": "Candidate observations postdate this snapshot"}
    # A replay uses the actual snapshot for each day, never today's scores sliced by release date.
    snapshot = {
        **snapshot,
        "models": [m for m in snapshot["models"] if str(m.get("releaseDate") or "")[:10] <= str(when)],
        "observations": [
            o for o in snapshot["observations"] if str(o.get("observedAt") or "")[:10] <= str(when)
        ],
    }
    specs = {k: v for k, v in roles["roles"].items() if k == "design" or k.startswith("design-")}
    shadow = dict(specs)
    for name, weights in experiment["weights"].items():
        shadow[name] = {**specs[name], "shadow_only": False, "weights": weights}
    augmented = _with_boards(snapshot, experiment)

    def picks(data, role_map):
        compiled = compile_lineup(data, {**roles, "roles": role_map}, models, lenses, overrides)
        return {
            lens: {name: [
                {key: c[key] for key in ("model_id", "effort", "role_score", "direct_coverage_pct",
                                         "inferred_coverage_pct", "inferred_from")}
                for c in role["candidates"]
            ] for name, role in profile["roles"].items()}
            for lens, profile in compiled["lenses"].items()
        }

    baseline = picks(snapshot, specs)
    proposed = picks(augmented, shadow)
    bids = {bid for group in (specs, shadow) for spec in group.values() for bid in spec["weights"]}
    return {
        "date": str(when), "observed_at": experiment["observed_at"],
        "scope": "Partial candidate boards, deterministic scoring without incumbent holds or nudges.",
        "unmapped_models": sorted({key.split("@")[0] for board in experiment["boards"].values()
                                   for key in board["values"]} - {m["id"] for m in snapshot["models"]}),
        "overlap": _overlap(augmented, bids), "baseline": baseline, "proposed": proposed,
    }
