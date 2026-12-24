"""Unit and negative regression tests for Closura Lineup compiler and schemas."""
from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from lineup.compiler import (
    compile_lineup,
    detect_effort_regressions,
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


if __name__ == "__main__":
    unittest.main()
