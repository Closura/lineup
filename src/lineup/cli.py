"""CLI entrypoint for Closura Lineup."""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml

from lineup import design_eval
from lineup.design_replay import compare_design, validate_experiment
from lineup.compiler import compile_lineup, merge_local_eval_overlays
from lineup.interpret import attach_interpretations
from lineup.orch_eval import (
    estimate_token_budget,
    make_mock_callers,
    openai_compat_chat,
    run_orch_eval,
    write_eval_overlay,
)
from lineup.qualitative import ingest_qualitative_dossiers
from lineup.readme_gen import update_readme
from lineup.replay import run_historical_replay
from lineup.schema import load_json, load_yaml, validate_json_schema, validate_repo_configs
from lineup.site_gen import write_site_bundle
from lineup.sources import load_priors_snapshot
from lineup.synthesis import apply_synthesis_mode
from lineup.triage import attach_failure_triage


def _repo_root(arg: str | None) -> Path:
    if arg:
        return Path(arg).resolve()
    return Path.cwd().resolve()


def _load_dossiers(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    ddir = repo_root / "dossiers"
    out: Dict[str, Dict[str, Any]] = {}
    if not ddir.exists():
        return out
    for p in sorted(ddir.glob("*.yaml")):
        data = load_yaml(p)
        mid = data.get("model_id") or p.stem
        out[mid] = data
    return out


def _source_weights(sources_cfg: Dict[str, Any]) -> Dict[str, float]:
    weights: Dict[str, float] = {}
    for tier_name, tier_data in (sources_cfg.get("tiers") or {}).items():
        for bucket in ("quantitative", "qualitative"):
            for src in tier_data.get(bucket) or []:
                weights[src["id"]] = 0.0 if tier_name == "candidate" else float(src.get("weight", 0.0))
    return weights


def _priors_url(sources_cfg: Dict[str, Any]) -> str:
    for src in ((sources_cfg.get("tiers") or {}).get("accepted") or {}).get("quantitative") or []:
        if src.get("id") == "priors":
            return src.get("snapshot_url") or src["url"]
    return "https://raw.githubusercontent.com/adamholter/priors/data-live/data/snapshots/latest.json.gz"


def cmd_check(args: argparse.Namespace) -> int:
    root = _repo_root(args.root)
    errors = validate_repo_configs(root)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print("OK: all Closura Lineup configs and schemas validated cleanly.")
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    root = _repo_root(args.root)
    roles_cfg = load_yaml(root / "config/roles.yaml")
    models_cfg = load_yaml(root / "config/models.yaml")
    lenses_cfg = load_yaml(root / "config/lenses.yaml")
    sources_cfg = load_yaml(root / "config/sources.yaml")
    overrides_cfg = load_yaml(root / "config/overrides.yaml")

    snap_src = args.snapshot or _priors_url(sources_cfg)
    snapshot = load_priors_snapshot(snap_src)
    snapshot = merge_local_eval_overlays(snapshot, root / "data/evals")
    fm_path = root / "config/failure-modes.yaml"
    failure_modes_cfg = load_yaml(fm_path) if fm_path.exists() else None

    prev_path = root / "profiles/lineup.json"
    prev_lineup = load_json(prev_path) if prev_path.exists() and not args.no_hysteresis else None

    lineup = compile_lineup(
        snapshot,
        roles_cfg,
        models_cfg,
        lenses_cfg,
        overrides_cfg,
        previous_lineup=prev_lineup,
        channel=args.channel,
        snapshot_source=snap_src,
    )

    mode = args.mode or (overrides_cfg.get("synthesis_mode") or {}).get("active", "3A")
    max_nudge = float((overrides_cfg.get("synthesis_mode") or {}).get("bounded_nudge_max_pts", 3.0))
    hyst = ((roles_cfg.get("global_gates") or {}).get("hysteresis") or {})
    min_gain = float(hyst.get("min_score_gain_to_swap", 2.0))
    min_cut = float(hyst.get("min_cost_reduction_pct_to_swap", 20.0))
    dossiers = _load_dossiers(root)
    lineup = apply_synthesis_mode(
        lineup,
        dossiers,
        _source_weights(sources_cfg),
        mode=mode,
        max_nudge_pts=max_nudge,
        min_score_gain=min_gain,
        min_cost_reduction_pct=min_cut,
    )
    lineup = attach_failure_triage(lineup, snapshot, failure_modes_cfg)
    lineup = attach_interpretations(
        lineup,
        snapshot,
        roles_cfg,
        dossiers=dossiers,
        cache_path=root / "data/interpretations.json",
        use_llm=bool(getattr(args, "llm_interpret", False)),
        force_refresh=bool(getattr(args, "refresh_interpretations", False)),
    )

    errs = validate_json_schema(lineup, root / "schemas/lineup.schema.json")
    if errs:
        for e in errs:
            print(f"SCHEMA ERROR: {e}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(json.dumps({"snapshot_date": lineup["snapshot_date"], "lenses": list(lineup["lenses"].keys()), "staging_count": len(lineup["staging_candidates"])}, indent=2))
        return 0

    prof_dir = root / "profiles"
    by_lens_dir = prof_dir / "by-lens"
    by_lens_dir.mkdir(parents=True, exist_ok=True)

    # Preserve previous `generated_at` when semantic output is unchanged so CI stays strictly no-op.
    if prev_lineup is not None:
        cur_cmp = {k: v for k, v in lineup.items() if k != "generated_at"}
        prev_cmp = {k: v for k, v in prev_lineup.items() if k != "generated_at"}
        if cur_cmp == prev_cmp and prev_lineup.get("generated_at"):
            lineup["generated_at"] = prev_lineup["generated_at"]

    (prof_dir / "lineup.json").write_text(json.dumps(lineup, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    (prof_dir / "lineup.yaml").write_text(
        "# Auto-generated by `lineup compile`. Do not edit manually.\n"
        + yaml.safe_dump(lineup, sort_keys=False, width=120),
        encoding="utf-8",
    )
    for lname, ldata in lineup["lenses"].items():
        lens_doc = {
            "schema": lineup["schema"],
            "version": lineup["version"],
            "channel": lineup["channel"],
            "snapshot_date": lineup["snapshot_date"],
            "synthesis_mode": lineup["synthesis_mode"],
            "lens": lname,
            "label": ldata["label"],
            "mode": ldata["mode"],
            "roles": ldata["roles"],
            "models": lineup["models"],
            "staging_candidates": lineup["staging_candidates"],
        }
        (by_lens_dir / f"{lname}.json").write_text(json.dumps(lens_doc, indent=2) + "\n", encoding="utf-8")

    if args.archive_snapshot:
        sdir = root / "data/snapshots"
        sdir.mkdir(parents=True, exist_ok=True)
        out_gz = sdir / f"{lineup['snapshot_date']}.json.gz"
        if not out_gz.exists():
            out_gz.write_bytes(gzip.compress(json.dumps(snapshot, separators=(",", ":")).encode("utf-8")))

    if not args.skip_readme:
        readme_path = root / "README.md"
        if readme_path.exists():
            update_readme(readme_path, lineup)

    if not getattr(args, "skip_site", False):
        if (root / "site").exists():
            write_site_bundle(root, master_lineup=lineup)

    print(
        f"Compiled Closura Lineup ({lineup['snapshot_date']}, mode={lineup['synthesis_mode']}, "
        f"lenses={len(lineup['lenses'])}, staging={len(lineup['staging_candidates'])})."
    )
    return 0


def cmd_design_replay(args: argparse.Namespace) -> int:
    root = _repo_root(args.root) / "config"
    sources = load_yaml(root / "sources.yaml")
    experiment = load_yaml(root / "design-replay.yaml")
    roles = load_yaml(root / "roles.yaml")
    validate_experiment(experiment, roles, sources)
    configs = [load_yaml(root / f"{key}.yaml") for key in ("models", "lenses", "overrides")]
    reports = [compare_design(load_priors_snapshot(path), experiment, roles, *configs)
               for path in args.snapshot or [_priors_url(sources)]]
    print(json.dumps(reports, indent=2))
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    root = _repo_root(args.root)
    roles_cfg = load_yaml(root / "config/roles.yaml")
    models_cfg = load_yaml(root / "config/models.yaml")
    lenses_cfg = load_yaml(root / "config/lenses.yaml")
    sources_cfg = load_yaml(root / "config/sources.yaml")
    overrides_cfg = load_yaml(root / "config/overrides.yaml")

    snap_src = args.snapshot or _priors_url(sources_cfg)
    snapshot = load_priors_snapshot(snap_src)
    snapshot = merge_local_eval_overlays(snapshot, root / "data/evals")
    fm_path = root / "config/failure-modes.yaml"
    failure_modes_cfg = load_yaml(fm_path) if fm_path.exists() else None
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]

    report = run_historical_replay(
        snapshot,
        roles_cfg,
        models_cfg,
        lenses_cfg,
        overrides_cfg,
        dossiers=_load_dossiers(root),
        source_weights=_source_weights(sources_cfg),
        modes=modes,
        lens=args.lens,
        limit=args.limit,
        curated_only=args.curated_only,
    )

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"# Historical Replay Report ({report['releases_tested']} releases, "
        f"with_pit_dossiers={report.get('releases_with_pit_dossiers', 0)}, "
        f"lens={report['lens']}, data={report['data_mode']})"
    )
    for mode, stats in report["summary"].items():
        print(
            f"  Mode {mode}: F1={stats['f1']:.3f}  P={stats['precision']:.3f}  R={stats['recall']:.3f}  "
            f"(TP={stats['tp']} FP={stats['fp']} TN={stats['tn']} FN={stats['fn']})"
        )
    if args.verbose:
        print("\nPer-release decisions:")
        for rec in report["records"]:
            verdicts = " | ".join(
                f"{m}:{'ACCEPT' if rec['decisions'][m]['accepted'] else 'SKIP'}({','.join(rec['decisions'][m]['top1_roles']) or '-'})"
                for m in modes
            )
            d_tag = f"qual={rec.get('pit_evidence_count', 0)}"
            print(
                f"  {rec['release_date']} {rec['model_id']:28s} {d_tag:6s} "
                f"keeper={str(rec['hindsight_keeper']):5s} [{verdicts}]"
            )
    return 0


def cmd_fetch_qual(args: argparse.Namespace) -> int:
    root = _repo_root(args.root)
    models_cfg = load_yaml(root / "config/models.yaml")
    sources_cfg = load_yaml(root / "config/sources.yaml")
    snap_src = args.snapshot or _priors_url(sources_cfg)
    snapshot = load_priors_snapshot(snap_src)
    snapshot = merge_local_eval_overlays(snapshot, root / "data/evals")
    fm_path = root / "config/failure-modes.yaml"
    failure_modes_cfg = load_yaml(fm_path) if fm_path.exists() else None

    stats = ingest_qualitative_dossiers(
        root,
        snapshot,
        models_cfg,
        sources_cfg,
        limit=args.limit,
        curated_only=args.curated_only,
        use_llm=args.use_llm,
        include_theo=not args.no_theo,
        include_simon=not args.no_simon,
        include_hn=not args.no_hn,
        max_hn_threads=args.max_hn_threads,
        hn_min_points=args.hn_min_points,
    )
    print(json.dumps(stats, indent=2))
    return 0


def cmd_build_site(args: argparse.Namespace) -> int:
    root = _repo_root(args.root)
    bundle = write_site_bundle(root, include_git_accepted=not args.no_git_accepted)
    diff_n = len(bundle.get("channel_diffs") or [])
    print(
        f"Built site bundle ({bundle.get('snapshot_date')}, "
        f"dossiers={len(bundle.get('dossiers') or {})}, "
        f"accepted={'yes' if (bundle.get('channels') or {}).get('accepted') else 'no'}, "
        f"channel_diffs={diff_n})."
    )
    return 0


def cmd_eval_orch(args: argparse.Namespace) -> int:
    root = _repo_root(args.root)
    workers = [w.strip() for w in args.workers.split(",") if w.strip()]
    if args.estimate:
        est = estimate_token_budget(
            num_workers=len(workers),
            orch_in_per_m=args.orch_in_price,
            orch_out_per_m=args.orch_out_price,
            worker_in_per_m=args.worker_in_price,
            worker_out_per_m=args.worker_out_price,
        )
        print(json.dumps(est, indent=2))
        return 0

    if args.dry_run:
        orch_caller, w_callers = make_mock_callers(args.mock_profile)
        res = run_orch_eval(
            candidate_model=args.model,
            effort=args.effort,
            fixed_workers=list(w_callers.keys()),
            orch_caller=orch_caller,
            worker_callers=w_callers,
        )
        print(json.dumps({k: v for k, v in res.items() if k != "details"}, indent=2))
        return 0

    orch_caller = lambda sp, up: openai_compat_chat(
        model=args.model,
        system_prompt=sp,
        user_prompt=up,
        base_url=args.base_url,
        api_key=args.api_key,
    )
    w_callers = {
        w: (
            lambda sp, up, wm=w: openai_compat_chat(
                model=wm,
                system_prompt=sp,
                user_prompt=up,
                base_url=args.worker_base_url or args.base_url,
                api_key=args.worker_api_key or args.api_key,
            )
        )
        for w in workers
    }
    res = run_orch_eval(
        candidate_model=args.model,
        effort=args.effort,
        fixed_workers=workers,
        orch_caller=orch_caller,
        worker_callers=w_callers,
    )
    if args.write_overlay:
        out_path = Path(args.out) if args.out else (root / "data/evals/orch-eval.json")
        write_eval_overlay(out_path, res)
    print(json.dumps({k: v for k, v in res.items() if k != "details"}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lineup", description="Closura Lineup CLI")
    p.add_argument("--root", default=None, help="Repository root (defaults to cwd)")
    sub = p.add_subparsers(dest="command", required=True)
    design_eval.add_parser(sub)
    design = sub.add_parser("design-replay", help="Compare candidate design weights without publishing")
    design.add_argument("--snapshot", action="append", help="Repeat for each dated Priors snapshot")
    design.set_defaults(func=cmd_design_replay)

    p_chk = sub.add_parser("check", help="Validate all configs, compiled profiles, and JSON schemas")
    p_chk.set_defaults(func=cmd_check)

    p_cmp = sub.add_parser("compile", help="Compile multi-lens profiles from Priors snapshot")
    p_cmp.add_argument("--snapshot", default=None, help="Path or URL to Priors snapshot (.json or .json.gz)")
    p_cmp.add_argument("--channel", default="auto-recommended", choices=["auto-recommended", "accepted"])
    p_cmp.add_argument("--mode", default=None, choices=["3A", "3B", "3C"])
    p_cmp.add_argument("--dry-run", action="store_true")
    p_cmp.add_argument("--no-hysteresis", action="store_true")
    p_cmp.add_argument("--skip-readme", action="store_true")
    p_cmp.add_argument("--skip-site", action="store_true")
    p_cmp.add_argument("--archive-snapshot", action="store_true")
    p_cmp.add_argument("--llm-interpret", action="store_true", help="Call configured LLM for uncached role insights")
    p_cmp.add_argument("--refresh-interpretations", action="store_true", help="Force regenerate cached LLM insights")
    p_cmp.set_defaults(func=cmd_compile)

    p_site = sub.add_parser("build-site", help="Build static data bundle for the web explorer in site/data/")
    p_site.add_argument("--no-git-accepted", action="store_true", help="Skip reading accepted branch from git")
    p_site.set_defaults(func=cmd_build_site)

    p_rep = sub.add_parser("replay", help="Run point-in-time historical replay backtest across 3A/3B/3C")
    p_rep.add_argument("--snapshot", default=None, help="Path or URL to Priors snapshot")
    p_rep.add_argument("--modes", default="3A,3B", help="Comma-separated modes to benchmark (e.g. 3A,3B,3C)")
    p_rep.add_argument("--lens", default="subs-standard")
    p_rep.add_argument("--limit", type=int, default=20)
    p_rep.add_argument("--curated-only", action="store_true")
    p_rep.add_argument("--json-out", default=None)
    p_rep.add_argument("--verbose", action="store_true")
    p_rep.set_defaults(func=cmd_replay)

    p_qual = sub.add_parser("fetch-qual", help="Ingest cited point-in-time qualitative dossiers (Theo, Simon, HN)")
    p_qual.add_argument("--snapshot", default=None, help="Path or URL to Priors snapshot")
    p_qual.add_argument("--limit", type=int, default=25, help="Number of historical releases to scan")
    p_qual.add_argument("--curated-only", action="store_true")
    p_qual.add_argument("--use-llm", action="store_true", help="Use configured OpenAI-compatible LLM for extraction")
    p_qual.add_argument("--no-theo", action="store_true")
    p_qual.add_argument("--no-simon", action="store_true")
    p_qual.add_argument("--no-hn", action="store_true")
    p_qual.add_argument("--max-hn-threads", type=int, default=2)
    p_qual.add_argument("--hn-min-points", type=int, default=40)
    p_qual.set_defaults(func=cmd_fetch_qual)

    p_orch = sub.add_parser("eval-orch", help="Run or cost-estimate the Day-1 Fixed-Worker Orchestration Eval")
    p_orch.add_argument("--model", default="mock-orchestrator", help="Candidate orchestrator model ID")
    p_orch.add_argument("--effort", default="high", help="Effort tag recorded in variantId")
    p_orch.add_argument(
        "--workers",
        default="deepseek-v4.1-flash-free,gpt-5.4-mini",
        help="Comma-separated cross-family fixed worker model IDs",
    )
    p_orch.add_argument("--estimate", action="store_true", help="Print token and USD cost estimate without calling APIs")
    p_orch.add_argument("--dry-run", action="store_true", help="Run full 20-task suite offline with mock callers")
    p_orch.add_argument("--mock-profile", default="strong", choices=["strong", "hoarder", "leaky", "rubber_stamp"])
    p_orch.add_argument("--base-url", default=None, help="OpenAI-compatible base URL for candidate orchestrator")
    p_orch.add_argument("--api-key", default=None)
    p_orch.add_argument("--worker-base-url", default=None, help="Optional separate base URL for fixed workers")
    p_orch.add_argument("--worker-api-key", default=None)
    p_orch.add_argument("--write-overlay", action="store_true", help="Write Priors-compatible overlay to data/evals/orch-eval.json")
    p_orch.add_argument("--out", default=None, help="Custom overlay output path")
    p_orch.add_argument("--orch-in-price", type=float, default=5.0)
    p_orch.add_argument("--orch-out-price", type=float, default=25.0)
    p_orch.add_argument("--worker-in-price", type=float, default=0.25)
    p_orch.add_argument("--worker-out-price", type=float, default=1.0)
    p_orch.set_defaults(func=cmd_eval_orch)

    return p


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
