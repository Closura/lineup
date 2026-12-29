"""Unit and negative regression tests for Closura Lineup compiler and schemas."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from lineup.compiler import (
    compile_lineup,
    detect_effort_regressions,
    effective_cents_for_lens,
    extract_priors_subscription_multipliers,
    filter_composite_effort_regressions,
    filter_pareto_dominated,
    index_snapshot,
    should_displace_incumbent,
)
from lineup.schema import load_yaml, validate_json_schema, validate_repo_configs

REPO_ROOT = Path(__file__).resolve().parent.parent


def _mini_snapshot():
    return {
        "date": "2026-12-23",
        "labs": [
            {"id": "anthropic", "name": "Anthropic"},
            {"id": "google", "name": "Google"},
            {"id": "deepseek", "name": "DeepSeek"},
            {"id": "acme", "name": "Acme Labs"},
        ],
        "models": [
            {"id": "claude-opus-5.5", "name": "Claude Opus 5.5", "labId": "anthropic", "releaseDate": "2026-09-22", "openWeights": False},
            {"id": "gemini-4-neon", "name": "Gemini 4 Neon", "labId": "google", "releaseDate": "2026-11-18", "openWeights": False},
            {"id": "deepseek-v4.1-flash-1214", "name": "DeepSeek V4.1 Flash", "labId": "deepseek", "releaseDate": "2026-12-14", "openWeights": True},
            {"id": "acme-day0-hype", "name": "Acme Day-0 Hype", "labId": "acme", "releaseDate": "2026-12-22", "openWeights": False},
        ],
        "variants": [
            {"id": "claude-opus-5.5@high", "modelId": "claude-opus-5.5", "effort": "high"},
            {"id": "gemini-4-neon@low", "modelId": "gemini-4-neon", "effort": "low"},
            {"id": "gemini-4-neon@medium", "modelId": "gemini-4-neon", "effort": "medium"},
            {"id": "gemini-4-neon@high", "modelId": "gemini-4-neon", "effort": "high"},
            {"id": "deepseek-v4.1-flash-1214@high", "modelId": "deepseek-v4.1-flash-1214", "effort": "high"},
            {"id": "acme-day0-hype@high", "modelId": "acme-day0-hype", "effort": "high"},
        ],
        "benchmarks": [
            {"id": "aa-frontiercode-2-0", "higherIsBetter": True, "unit": "%"},
            {"id": "aa-terminalbench-v4-1", "higherIsBetter": True, "unit": "%"},
            {"id": "aa-automationbench-aa", "higherIsBetter": True, "unit": "%"},
            {"id": "aa-omniscience-v1-1-non-hallucination", "higherIsBetter": True, "unit": "%"},
            {"id": "aa-intelligence-index-v5.1.1", "higherIsBetter": True, "unit": "pts"},
            {"id": "openrouter-tool-errors", "higherIsBetter": False, "unit": "%"},
            {"id": "t3-turn-time", "higherIsBetter": False, "unit": "sec"},
        ],
        "observations": [
            # FrontierCode: Neon medium regresses badly below Neon low (overthinking trap)
            {"benchmarkId": "aa-frontiercode-2-0", "variantId": "claude-opus-5.5@high", "value": 88.0},
            {"benchmarkId": "aa-frontiercode-2-0", "variantId": "gemini-4-neon@low", "value": 80.0},
            {"benchmarkId": "aa-frontiercode-2-0", "variantId": "gemini-4-neon@medium", "value": 72.0},
            {"benchmarkId": "aa-frontiercode-2-0", "variantId": "gemini-4-neon@high", "value": 86.0},
            {"benchmarkId": "aa-frontiercode-2-0", "variantId": "deepseek-v4.1-flash-1214@high", "value": 74.0},
            # TerminalBench
            {"benchmarkId": "aa-terminalbench-v4-1", "variantId": "claude-opus-5.5@high", "value": 84.0},
            {"benchmarkId": "aa-terminalbench-v4-1", "variantId": "gemini-4-neon@low", "value": 78.0},
            {"benchmarkId": "aa-terminalbench-v4-1", "variantId": "gemini-4-neon@high", "value": 83.0},
            {"benchmarkId": "aa-terminalbench-v4-1", "variantId": "deepseek-v4.1-flash-1214@high", "value": 71.0},
            # AutomationBench
            {"benchmarkId": "aa-automationbench-aa", "variantId": "claude-opus-5.5@high", "value": 85.0},
            {"benchmarkId": "aa-automationbench-aa", "variantId": "gemini-4-neon@low", "value": 79.0},
            {"benchmarkId": "aa-automationbench-aa", "variantId": "gemini-4-neon@high", "value": 82.0},
            {"benchmarkId": "aa-automationbench-aa", "variantId": "deepseek-v4.1-flash-1214@high", "value": 70.0},
            # Non-hallucination
            {"benchmarkId": "aa-omniscience-v1-1-non-hallucination", "variantId": "claude-opus-5.5@high", "value": 80.0},
            {"benchmarkId": "aa-omniscience-v1-1-non-hallucination", "variantId": "gemini-4-neon@low", "value": 75.0},
            {"benchmarkId": "aa-omniscience-v1-1-non-hallucination", "variantId": "gemini-4-neon@high", "value": 79.0},
            {"benchmarkId": "aa-omniscience-v1-1-non-hallucination", "variantId": "deepseek-v4.1-flash-1214@high", "value": 69.0},
            # AA index for staging test (acme-day0-hype has high AA claim but low coverage & no tool errors)
            {"benchmarkId": "aa-intelligence-index-v5.1.1", "variantId": "acme-day0-hype@high", "value": 64.0},
            # Tool errors
            {"benchmarkId": "openrouter-tool-errors", "variantId": "claude-opus-5.5@high", "value": 0.4},
            {"benchmarkId": "openrouter-tool-errors", "variantId": "gemini-4-neon@high", "value": 0.5},
            {"benchmarkId": "openrouter-tool-errors", "variantId": "deepseek-v4.1-flash-1214@high", "value": 1.1},
            # T3 cost/duration
            {"benchmarkId": "t3-turn-time", "variantId": "claude-opus-5.5@high", "costUsd": 0.50, "durationSec": 90},
            {"benchmarkId": "t3-turn-time", "variantId": "gemini-4-neon@low", "costUsd": 0.15, "durationSec": 45},
            {"benchmarkId": "t3-turn-time", "variantId": "gemini-4-neon@high", "costUsd": 0.40, "durationSec": 110},
            {"benchmarkId": "t3-turn-time", "variantId": "deepseek-v4.1-flash-1214@high", "costUsd": 0.02, "durationSec": 35},
        ],
    }


class CompilerTests(unittest.TestCase):
    def test_domain_picks_need_domain_results_and_leave_staging_unchanged(self):
        config = [load_yaml(REPO_ROOT / f"config/{name}.yaml")
                  for name in ("roles", "models", "lenses", "overrides")]
        snapshot = _mini_snapshot()
        baseline = compile_lineup(snapshot, *config)
        boards = {
            "lawyer": ("vals-legal-research", "aa-harvey-lab-aa"),
            "physicist": ("aa-critpt-v2", "aa-frontierphysics"),
            "mathematician": ("vals-proofbench-v1.1", "frontiermath-tier-4-v2"),
        }
        for name, ids in boards.items():
            self.assertFalse(baseline["lenses"]["unlimited"]["roles"][name]["candidates"])
            for bid in ids:
                snapshot["benchmarks"].append({"id": bid, "higherIsBetter": True})
                for variant in ("claude-opus-5.5@high", "acme-day0-hype@high"):
                    snapshot["observations"].append({"benchmarkId": bid, "variantId": variant, "value": 80})
        compiled = compile_lineup(snapshot, *config)
        self.assertEqual(baseline["staging_candidates"], compiled["staging_candidates"])
        for name in boards:
            picks = compiled["lenses"]["unlimited"]["roles"][name]["candidates"]
            self.assertEqual(picks[0]["model_id"], "claude-opus-5.5")

    def test_repo_configs_validate_cleanly(self):
        errors = validate_repo_configs(REPO_ROOT)
        self.assertEqual(errors, [])

    def test_detects_overthinking_effort_regression(self):
        idx = index_snapshot(_mini_snapshot())
        regressed = detect_effort_regressions(idx, ["aa-frontiercode-2-0"], drop_threshold=2.0)
        self.assertIn(("gemini-4-neon", "medium"), regressed)
        self.assertNotIn(("gemini-4-neon", "high"), regressed)

    def test_pareto_filter_drops_dominated_candidates(self):
        cands = [
            {"model_id": "a", "role_score": 90.0, "effective_cents_per_turn": 1.0},
            {"model_id": "b", "role_score": 85.0, "effective_cents_per_turn": 1.5},  # dominated by a
            {"model_id": "c", "role_score": 80.0, "effective_cents_per_turn": 0.1},  # cheaper -> kept
        ]
        kept = filter_pareto_dominated(cands, cost_tolerance_pct=2.0)
        self.assertEqual([x["model_id"] for x in kept], ["a", "c"])

    def test_hysteresis_blocks_tiny_noise_swap(self):
        inc = {"role_score": 85.0, "effective_cents_per_turn": 1.0}
        noisy = {"role_score": 86.2, "effective_cents_per_turn": 0.95}
        clear_win = {"role_score": 87.5, "effective_cents_per_turn": 1.0}
        cheaper_win = {"role_score": 85.1, "effective_cents_per_turn": 0.70}
        self.assertFalse(should_displace_incumbent(inc, noisy, 2.0, 20.0))
        self.assertTrue(should_displace_incumbent(inc, clear_win, 2.0, 20.0))
        self.assertTrue(should_displace_incumbent(inc, cheaper_win, 2.0, 20.0))

    def test_compile_lenses_and_day0_quarantine(self):
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")

        lineup = compile_lineup(_mini_snapshot(), roles, models, lenses, overrides)
        schema_errs = validate_json_schema(lineup, REPO_ROOT / "schemas/lineup.schema.json")
        self.assertEqual(schema_errs, [])

        # Free-tier lens must only emit free models.
        free_small = lineup["lenses"]["free-tier"]["roles"]["small"]["candidates"]
        self.assertTrue(len(free_small) >= 1)
        self.assertTrue(all(c["effective_cents_per_turn"] == 0.0 for c in free_small))

        # Day-0 hype model must be quarantined in staging_candidates.
        stg = {s["model_id"]: s for s in lineup["staging_candidates"]}
        self.assertIn("acme-day0-hype", stg)
        self.assertEqual(stg["acme-day0-hype"]["status"], "quarantined")
        self.assertTrue(any("tool_error" in r for r in stg["acme-day0-hype"]["quarantine_reasons"]))

    def test_negative_schema_rejects_invalid_channel(self):
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")

        bad = compile_lineup(_mini_snapshot(), roles, models, lenses, overrides)
        bad["channel"] = "invalid-branch"
        errs = validate_json_schema(bad, REPO_ROOT / "schemas/lineup.schema.json")
        self.assertTrue(len(errs) > 0)

    def test_live_priors_subscription_multiplier_overrides_stale_config(self):
        snap = _mini_snapshot()
        snap["benchmarks"].append({"id": "subscription-token-price", "higherIsBetter": False, "unit": "usd"})
        snap["observations"].append(
            {
                "benchmarkId": "subscription-token-price",
                "variantId": "claude-opus-5.5@high",
                "value": 0.01504,
                "details": {
                    "plan": "ChatGPT Pro 20x",
                    "feeUsd": 200,
                    "listPrice": {"cached": 0.5, "input": 5.0, "output": 30.0},
                    "mix": {"cache": 0.97, "input": 0.0, "cacheWrite": 0.025, "output": 0.005},
                },
            }
        )
        idx = index_snapshot(snap)
        mults = extract_priors_subscription_multipliers(idx)
        self.assertIn("claude-opus-5.5", mults)
        self.assertAlmostEqual(mults["claude-opus-5.5"]["subsidy_multiple"], 52.61, places=1)
        lens_spec = {"mode": "subscription_multipliers", "multipliers": {"claude-opus-5.5": {"subsidy_multiple": 15.3}}}
        elig, cents = effective_cents_for_lens("claude-opus-5.5", {}, 1.0, lens_spec, mults)
        self.assertTrue(elig)
        # Live ~52.6x (~1.90c) must override stale 15.3x (~6.54c)
        self.assertLess(cents, 2.0)

    def test_free_tier_available_does_not_fake_zero_cost_in_subs_standard(self):
        lens_spec = {"mode": "subscription_multipliers", "multipliers": {"m": {"subsidy_multiple": 50.0}}}
        elig, cents = effective_cents_for_lens("m", {"free_tier_available": True}, None, lens_spec, {})
        self.assertTrue(elig)
        self.assertIsNone(cents)
        # Meanwhile free-tier lens still admits it at 0.0c
        elig_free, cents_free = effective_cents_for_lens("m", {"free_tier_available": True}, None, {"mode": "free_only"}, {})
        self.assertTrue(elig_free)
        self.assertEqual(cents_free, 0.0)

    def test_composite_effort_regression_ignores_single_side_benchmark_dip_when_composite_rises(self):
        kept, dropped = filter_composite_effort_regressions(
            [
                {"model_id": "m", "effort": "medium", "role_score": 82.0},
                {"model_id": "m", "effort": "high", "role_score": 89.0},
                {"model_id": "m", "effort": "xhigh", "role_score": 85.0},  # regressed 4 pts below high
            ],
            drop_threshold=2.0,
        )
        self.assertEqual([c["effort"] for c in kept], ["medium", "high"])
        self.assertEqual(dropped, 1)

    def test_family_pareto_preserves_multi_lab_runners_up_and_drops_equal_score_duplicates(self):
        cands = [
            {"model_id": "opus", "family": "claude", "effort": "high", "role_score": 94.0, "effective_cents_per_turn": 2.0},
            {"model_id": "neon", "family": "gemini", "effort": "high", "role_score": 92.5, "effective_cents_per_turn": 2.4},
            {"model_id": "astra", "family": "openai", "effort": "medium", "role_score": 95.0, "effective_cents_per_turn": 2.0},
            {"model_id": "astra", "family": "openai", "effort": "high", "role_score": 95.0, "effective_cents_per_turn": 4.2},
        ]
        kept = filter_pareto_dominated(cands, cost_tolerance_pct=2.0, by_family=True)
        pairs = {(c["model_id"], c["effort"]) for c in kept}
        self.assertIn(("opus", "high"), pairs)
        self.assertIn(("neon", "high"), pairs)  # preserved across families
        self.assertIn(("astra", "medium"), pairs)
        self.assertNotIn(("astra", "high"), pairs)  # equal score at higher cost pruned

    def test_single_effort_benchmark_preserves_full_measured_coverage(self):
        snap = _mini_snapshot()
        snap["models"].append(
            {"id": "gpt-6.3-astra", "name": "GPT-6.3 Astra", "labId": "openai", "releaseDate": "2026-12-11", "openWeights": False}
        )
        snap["variants"].extend(
            [
                {"id": "gpt-6.3-astra@medium", "modelId": "gpt-6.3-astra", "effort": "medium"},
                {"id": "gpt-6.3-astra@max", "modelId": "gpt-6.3-astra", "effort": "max"},
            ]
        )
        snap["benchmarks"].extend(
            [
                {"id": "aa-3d", "higherIsBetter": True, "unit": "elo"},
                {"id": "blueprintbench-2", "higherIsBetter": True, "unit": "%"},
            ]
        )
        snap["observations"].extend(
            [
                {"benchmarkId": "aa-3d", "variantId": "gpt-6.3-astra@max", "value": 1800.0},
                {"benchmarkId": "blueprintbench-2", "variantId": "gpt-6.3-astra@max", "value": 90.0},
                {"benchmarkId": "openrouter-tool-errors", "variantId": "gpt-6.3-astra@max", "value": 0.5},
                {"benchmarkId": "t3-turn-time", "variantId": "gpt-6.3-astra@medium", "costUsd": 1.0, "durationSec": 210},
            ]
        )
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")
        lineup = compile_lineup(snap, roles, models, lenses, overrides)
        cands_3d = lineup["lenses"]["subs-standard"]["roles"]["3d"]["candidates"]
        self.assertTrue(any(c["model_id"] == "gpt-6.3-astra" and c["coverage_pct"] == 55.0 for c in cands_3d))

    def test_default_t3_cost_and_latency_fallback_scales_by_effort(self):
        snap = _mini_snapshot()
        snap["models"].append(
            {"id": "gemini-4-helium", "name": "Gemini 4 Helium", "labId": "google", "releaseDate": "2026-12-18", "openWeights": False}
        )
        snap["variants"].extend(
            [
                {"id": "gemini-4-helium@default", "modelId": "gemini-4-helium", "effort": "default"},
                {"id": "gemini-4-helium@high", "modelId": "gemini-4-helium", "effort": "high"},
            ]
        )
        for bid in ("aa-frontiercode-2-0", "aa-terminalbench-v4-1", "aa-automationbench-aa", "aa-omniscience-v1-1-non-hallucination"):
            snap["observations"].append({"benchmarkId": bid, "variantId": "gemini-4-helium@high", "value": 85.0})
        snap["observations"].extend(
            [
                {"benchmarkId": "openrouter-tool-errors", "variantId": "gemini-4-helium@high", "value": 0.9},
                {"benchmarkId": "t3-turn-time", "variantId": "gemini-4-helium@default", "costUsd": 0.27, "durationSec": 140},
            ]
        )
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")
        lineup = compile_lineup(snap, roles, models, lenses, overrides)
        daily_cands = lineup["lenses"]["subs-standard"]["roles"]["daily"]["candidates"]
        helium = next((c for c in daily_cands if c["model_id"] == "gemini-4-helium" and c["effort"] == "high"), None)
        self.assertIsNotNone(helium)
        self.assertGreater(helium["effective_cents_per_turn"], 0.0)
        self.assertIsNotNone(helium["minutes_per_turn"])

    def test_unlimited_lens_is_cost_and_time_blind_while_fast_lens_enforces_latency_caps(self):
        snap = _mini_snapshot()
        snap["models"].extend(
            [
                {"id": "claude-opus-5.6", "name": "Claude Opus 5.6", "labId": "anthropic", "releaseDate": "2026-12-21", "openWeights": False},
                {"id": "claude-sonnet-5.6", "name": "Claude Sonnet 5.6", "labId": "anthropic", "releaseDate": "2026-12-21", "openWeights": False},
                {"id": "kimi-k3.2-flash", "name": "Kimi K3.2 Flash", "labId": "moonshot", "releaseDate": "2026-12-10", "openWeights": True},
            ]
        )
        snap["variants"].extend(
            [
                {"id": "claude-opus-5.6@high", "modelId": "claude-opus-5.6", "effort": "high"},
                {"id": "claude-opus-5.6@max", "modelId": "claude-opus-5.6", "effort": "max"},
                {"id": "claude-sonnet-5.6@low", "modelId": "claude-sonnet-5.6", "effort": "low"},
                {"id": "kimi-k3.2-flash@max", "modelId": "kimi-k3.2-flash", "effort": "max"},
            ]
        )
        for bid in ("aa-frontiercode-2-0", "aa-terminalbench-v4-1", "frontierswe-v2", "aa-automationbench-aa", "aa-briefcase", "aa-omniscience-v1-1-non-hallucination"):
            snap["observations"].append({"benchmarkId": bid, "variantId": "claude-opus-5.6@high", "value": 88.0})
            snap["observations"].append({"benchmarkId": bid, "variantId": "claude-opus-5.6@max", "value": 96.0})
            snap["observations"].append({"benchmarkId": bid, "variantId": "claude-sonnet-5.6@low", "value": 78.0})
            snap["observations"].append({"benchmarkId": bid, "variantId": "kimi-k3.2-flash@max", "value": 82.0})
        snap["observations"].extend(
            [
                {"benchmarkId": "openrouter-tool-errors", "variantId": "claude-opus-5.6@max", "value": 0.4},
                {"benchmarkId": "openrouter-tool-errors", "variantId": "claude-sonnet-5.6@low", "value": 0.4},
                {"benchmarkId": "openrouter-tool-errors", "variantId": "kimi-k3.2-flash@max", "value": 0.4},
                {"benchmarkId": "aa-output-speed", "variantId": "claude-sonnet-5.6@low", "value": 170.0},
                {"benchmarkId": "t3-turn-time", "variantId": "claude-opus-5.6@high", "costUsd": 1.2, "durationSec": 350},
                # Exceeds api-payg ($4.50) and time caps, but should win unlimited on BOTH @advisor and @daily!
                {"benchmarkId": "t3-turn-time", "variantId": "claude-opus-5.6@max", "costUsd": 9.5, "durationSec": 1500},
                # Fast turn time (1.25m <= 2.5m fast cap on @daily, strictly faster than mini-snapshot incumbents).
                {"benchmarkId": "t3-turn-time", "variantId": "claude-sonnet-5.6@low", "costUsd": 0.22, "durationSec": 75},
            ]
        )
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")
        lineup = compile_lineup(snap, roles, models, lenses, overrides)

        # Unlimited is truly cost- and time-blind: @max wins both @advisor AND @daily, 1 effort per model.
        unlim_adv = lineup["lenses"]["unlimited"]["roles"]["advisor"]["candidates"]
        opus_entries = [c for c in unlim_adv if c["model_id"] == "claude-opus-5.6"]
        self.assertEqual(len(opus_entries), 1)
        self.assertEqual(opus_entries[0]["effort"], "max")
        unlim_daily = lineup["lenses"]["unlimited"]["roles"]["daily"]["candidates"]
        self.assertEqual(unlim_daily[0]["model_id"], "claude-opus-5.6")
        self.assertEqual(unlim_daily[0]["effort"], "max")

        # Fast lens strictly enforces fast_max_minutes_per_turn (2.5m on @daily) and requires measured latency.
        fast_daily = lineup["lenses"]["fast"]["roles"]["daily"]["candidates"]
        self.assertTrue(any(c["model_id"] == "claude-sonnet-5.6" and c["effort"] == "low" for c in fast_daily))
        self.assertFalse(any(c["model_id"] == "claude-opus-5.6" for c in fast_daily))
        self.assertFalse(any(c["model_id"] == "kimi-k3.2-flash" for c in fast_daily))
        sonnet_fast = next(c for c in fast_daily if c["model_id"] == "claude-sonnet-5.6")
        self.assertEqual(sonnet_fast["output_tok_s"], 170.0)

    def test_interpretations_attach_grounded_evidence_for_every_role(self):
        from lineup.interpret import attach_interpretations

        snap = _mini_snapshot()
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")
        lineup = compile_lineup(snap, roles, models, lenses, overrides)
        lineup = attach_interpretations(lineup, snap, roles)
        for lname, ldata in lineup["lenses"].items():
            for rname, rdata in ldata["roles"].items():
                interp = rdata.get("interpretation")
                self.assertIsInstance(interp, dict, f"Missing interpretation for {lname}/{rname}")
                for key in ("summary", "why_won", "catch", "when_to_switch"):
                    self.assertTrue(interp.get(key), f"Empty {key} for {lname}/{rname}")
                    self.assertNotIn("—", interp[key])

    def test_published_analyst_notes_name_the_compiled_pick(self):
        profiles = json.loads((REPO_ROOT / "profiles/lineup.json").read_text())
        for lens, lens_data in profiles["lenses"].items():
            for role, data in lens_data["roles"].items():
                if data["candidates"] and data["interpretation"]["author"] != "fallback":
                    top = data["candidates"][0]
                    prefix = f"Run {top['model_id']}@{top['effort']} "
                    self.assertTrue(data["interpretation"]["summary"].startswith(prefix), (lens, role))

    def test_analyst_cannot_replace_the_compiled_pick(self):
        from lineup.interpret import attach_interpretations

        for lens, role, held in (("fast", "design", False), ("api-payg", "physicist", True)):
            with self.subTest(lens=lens, role=role), tempfile.TemporaryDirectory() as td:
                data = {"hysteresis_hold": held, "candidates": [
                    {"model_id": "first", "effort": "high", "family": "a",
                     "role_score": 93.7, "coverage_pct": 100},
                    {"model_id": "second", "effort": "low", "family": "b",
                     "role_score": 95.3 if held else 81.1, "coverage_pct": 100},
                ]}
                lineup = {"lenses": {lens: {"roles": {role: data}}}}
                cache = Path(td) / "notes.json"

                def attach(pick, switch="second@low"):
                    def analyst(packet):
                        return {"summary": f"Run {pick} for this role.", "why_won": "Role fit.",
                                "catch": "Latency.", "when_to_switch": f"Try {switch}."}, "llm:test"
                    attach_interpretations(lineup, _mini_snapshot(), {}, cache_path=cache,
                                           llm_caller=analyst)
                    return data["interpretation"]

                for note in (attach("second@low"), attach("first@low"), attach("first@high", "first@high")):
                    self.assertEqual(note["author"], "fallback")
                    self.assertIn("first@high", note["why_won"])
                    if held:
                        self.assertIn("threshold", note["why_won"])
                    self.assertFalse(cache.exists())

                self.assertEqual(attach("first@high")["author"], "llm:test")
                stored = json.loads(cache.read_text())
                stored["entries"][f"{lens}:{role}"]["summary"] = "Run second@low instead."
                cache.write_text(json.dumps(stored))
                attach_interpretations(lineup, _mini_snapshot(), {}, cache_path=cache)
                self.assertEqual(data["interpretation"]["author"], "fallback")
                self.assertIn("first@high", data["interpretation"]["why_won"])

    def test_llm_interpretations_hash_cache_reuses_without_extra_calls(self):
        from lineup.interpret import attach_interpretations

        snap = _mini_snapshot()
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")

        calls = {"n": 0}

        def fake_llm(packet):
            calls["n"] += 1
            return (
                {
                    "summary": f"Run {packet['winner']} for @{packet['role']} — crisp analyst summary.",
                    "why_won": "Clear lead on core benchmarks.",
                    "catch": "Watch turn latency.",
                    "when_to_switch": "Swap to #2 when speed matters.",
                },
                "llm:test-model",
            )

        with tempfile.TemporaryDirectory() as td:
            cache_file = Path(td) / "interpretations.json"
            lu1 = compile_lineup(snap, roles, models, lenses, overrides)
            attach_interpretations(lu1, snap, roles, cache_path=cache_file, use_llm=True, llm_caller=fake_llm, max_workers=1)
            first_calls = calls["n"]
            self.assertGreater(first_calls, 0)
            self.assertTrue(cache_file.exists())
            adv = lu1["lenses"]["subs-standard"]["roles"]["daily"]["interpretation"]
            self.assertEqual(adv["author"], "llm:test-model")
            self.assertNotIn("—", adv["summary"])

            # Second run with identical snapshot must hit cache with 0 LLM calls.
            lu2 = compile_lineup(snap, roles, models, lenses, overrides)
            attach_interpretations(lu2, snap, roles, cache_path=cache_file, use_llm=True, llm_caller=fake_llm, max_workers=1)
            self.assertEqual(calls["n"], first_calls)
            self.assertEqual(lu2["lenses"]["subs-standard"]["roles"]["daily"]["interpretation"]["author"], "llm:test-model")

    def test_staging_excludes_anonymous_and_pre_rl_checkpoints(self):
        snap = _mini_snapshot()
        snap["models"].extend(
            [
                {"id": "vals-model-deadbeef", "name": "Anonymous Model", "labId": "openai", "releaseDate": "2026-12-20", "openWeights": False},
                {"id": "aa-beam-2-pre-rl-checkpoint", "name": "Beam 2 Pre-RL", "labId": "meta", "releaseDate": "2026-12-20", "openWeights": True},
            ]
        )
        snap["variants"].extend(
            [
                {"id": "vals-model-deadbeef@max", "modelId": "vals-model-deadbeef", "effort": "max"},
                {"id": "aa-beam-2-pre-rl-checkpoint@max", "modelId": "aa-beam-2-pre-rl-checkpoint", "effort": "max"},
            ]
        )
        snap["observations"].extend(
            [
                {"benchmarkId": "aa-intelligence-index-v5.1", "variantId": "vals-model-deadbeef@max", "value": 60.0},
                {"benchmarkId": "aa-intelligence-index-v5.1", "variantId": "aa-beam-2-pre-rl-checkpoint@max", "value": 45.0},
            ]
        )
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")
        lineup = compile_lineup(snap, roles, models, lenses, overrides)
        stg_ids = {s["model_id"] for s in lineup["staging_candidates"]}
        self.assertNotIn("vals-model-deadbeef", stg_ids)
        self.assertNotIn("aa-beam-2-pre-rl-checkpoint", stg_ids)


if __name__ == "__main__":
    unittest.main()
