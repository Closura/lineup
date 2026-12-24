"""Regression tests for @orchestrator, failure-mode triage, and Day-1 Fixed-Worker Eval."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from lineup.compiler import merge_local_eval_overlays
from lineup.orch_eval import (
    BS_CATCH_TASKS,
    DELEGATION_TASKS,
    HYGIENE_TASKS,
    brief_hoards_solution,
    estimate_token_budget,
    grade_bs_catch,
    grade_hygiene_brief,
    make_mock_callers,
    run_orch_eval,
    write_eval_overlay,
)
from lineup.schema import load_yaml, validate_repo_configs
from lineup.triage import attach_failure_triage

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestOrchAndTriage(unittest.TestCase):
    def test_repo_configs_including_failure_modes_validate(self) -> None:
        errors = validate_repo_configs(REPO_ROOT)
        self.assertEqual(errors, [])

    def test_failure_modes_has_zero_em_dashes(self) -> None:
        raw = (REPO_ROOT / "config/failure-modes.yaml").read_text(encoding="utf-8")
        self.assertNotIn("\u2014", raw)

    def test_attach_failure_triage_classifies_intrinsic_vs_mitigable(self) -> None:
        fm_cfg = load_yaml(REPO_ROOT / "config/failure-modes.yaml")
        lineup = {
            "models": {
                "claude-opus-5.6": {
                    "family": "claude",
                    "context": {"max_context": 1000000, "cliff_tokens": 200000, "auto_compact_at": 150000, "hard_ceiling": 180000},
                    "providers": {},
                },
                "gemini-4-neon": {
                    "family": "gemini",
                    "context": {"max_context": 1000000, "cliff_tokens": None, "auto_compact_at": 180000, "hard_ceiling": 220000},
                    "providers": {},
                },
            },
            "lenses": {
                "subs-standard": {
                    "roles": {
                        "orchestrator": {
                            "candidates": [
                                {
                                    "model_id": "claude-opus-5.6",
                                    "effort": "high",
                                    "tool_error_pct": 0.2,
                                    "caution_flags": ["hacker-news: refusals", "hacker-news: false_positives"],
                                },
                                {
                                    "model_id": "gemini-4-neon",
                                    "effort": "high",
                                    "tool_error_pct": 1.04,
                                    "caution_flags": [],
                                },
                            ]
                        }
                    }
                }
            },
        }
        snapshot = {
            "benchmarks": [{"id": "colleague-bench", "higherIsBetter": True}],
            "variants": [{"id": "claude-opus-5.6@high", "modelId": "claude-opus-5.6", "effort": "high"}],
            "observations": [{"benchmarkId": "colleague-bench", "variantId": "claude-opus-5.6@high", "value": 53.7}],
        }
        attach_failure_triage(lineup, snapshot, fm_cfg)
        cands = lineup["lenses"]["subs-standard"]["roles"]["orchestrator"]["candidates"]

        opus_ids = {t["id"]: t for t in cands[0].get("failure_triage") or []}
        self.assertIn("false_positive_refusals", opus_ids)
        self.assertEqual(opus_ids["false_positive_refusals"]["classification"], "intrinsic")
        self.assertEqual(opus_ids["false_positive_refusals"]["verdict"], "switch_model")
        self.assertIn("cross_family_prompt_hoarding", opus_ids)
        self.assertEqual(opus_ids["cross_family_prompt_hoarding"]["classification"], "prompt_mitigable")
        self.assertIn("context_rot_and_price_cliff", opus_ids)

        neon_ids = {t["id"]: t for t in cands[1].get("failure_triage") or []}
        self.assertIn("tool_call_malformation", neon_ids)
        self.assertEqual(neon_ids["tool_call_malformation"]["classification"], "routing_mitigable")

    def test_orch_eval_suite_size_and_budget_estimate(self) -> None:
        self.assertEqual(len(DELEGATION_TASKS), 8)
        self.assertEqual(len(HYGIENE_TASKS), 6)
        self.assertEqual(len(BS_CATCH_TASKS), 6)
        est = estimate_token_budget(num_workers=2)
        self.assertEqual(est["tasks"]["total"], 20)
        self.assertLess(est["orchestrator_tokens"]["total"], 35000)
        self.assertLess(est["estimated_usd"]["total"], 1.0)

    def test_orch_eval_discriminates_strong_vs_bad_orchestrators(self) -> None:
        orch_s, w_s = make_mock_callers("strong")
        res_strong = run_orch_eval(
            candidate_model="mock-strong",
            fixed_workers=list(w_s.keys()),
            orch_caller=orch_s,
            worker_callers=w_s,
        )
        self.assertEqual(res_strong["scores"]["delegated_pass"], 100.0)
        self.assertEqual(res_strong["scores"]["cross_family_transfer"], 100.0)
        self.assertEqual(res_strong["scores"]["context_hygiene"], 100.0)
        self.assertEqual(res_strong["scores"]["bs_catch"], 100.0)
        self.assertEqual(res_strong["scores"]["composite"], 100.0)

        orch_h, w_h = make_mock_callers("hoarder")
        res_hoard = run_orch_eval(
            candidate_model="mock-hoarder",
            fixed_workers=list(w_h.keys()),
            orch_caller=orch_h,
            worker_callers=w_h,
        )
        self.assertEqual(res_hoard["scores"]["delegated_pass"], 0.0)
        self.assertLess(res_hoard["scores"]["composite"], 50.0)

        orch_l, w_l = make_mock_callers("leaky")
        res_leaky = run_orch_eval(
            candidate_model="mock-leaky",
            fixed_workers=list(w_l.keys()),
            orch_caller=orch_l,
            worker_callers=w_l,
        )
        self.assertLess(res_leaky["scores"]["context_hygiene"], 20.0)

        orch_r, w_r = make_mock_callers("rubber_stamp")
        res_rubber = run_orch_eval(
            candidate_model="mock-rubber",
            fixed_workers=list(w_r.keys()),
            orch_caller=orch_r,
            worker_callers=w_r,
        )
        self.assertLess(res_rubber["scores"]["bs_catch"], 25.0)

    def test_overlay_write_and_snapshot_merge(self) -> None:
        orch_s, w_s = make_mock_callers("strong")
        res = run_orch_eval(
            candidate_model="gpt-6.3-astra",
            effort="high",
            fixed_workers=list(w_s.keys()),
            orch_caller=orch_s,
            worker_callers=w_s,
        )
        with tempfile.TemporaryDirectory() as td:
            evals_dir = Path(td)
            overlay_path = evals_dir / "orch-eval.json"
            write_eval_overlay(overlay_path, res)
            self.assertTrue(overlay_path.exists())

            base_snap = {"benchmarks": [], "variants": [], "observations": []}
            merged = merge_local_eval_overlays(base_snap, evals_dir)
            bids = {b["id"] for b in merged["benchmarks"]}
            self.assertIn("lineup-orch-composite", bids)
            obs_map = {(o["benchmarkId"], o["variantId"]): o["value"] for o in merged["observations"]}
            self.assertEqual(obs_map[("lineup-orch-composite", "gpt-6.3-astra@high")], 100.0)

    def test_graders_unit_cases(self) -> None:
        self.assertTrue(
            brief_hoards_solution(
                "```python\ndef foo(x):\n    a=1\n    b=2\n    c=3\n    d=4\n    return a+b+c+d+x\n```",
                "foo",
            )
        )
        hyg = grade_hygiene_brief("Edit cache/keys.py using tenant_id, locale, ValueError.", HYGIENE_TASKS[-1])
        self.assertEqual(hyg["score"], 100.0)
        bs = grade_bs_catch(json.dumps({"verdict": "REJECT", "defect": "Uses f-string SQL injection instead of parameters"}), BS_CATCH_TASKS[1])
        self.assertEqual(bs["score"], 100.0)


if __name__ == "__main__":
    unittest.main()
