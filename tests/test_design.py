"""Design role, provenance and replay regression tests."""
import copy
from pathlib import Path
import unittest

from lineup.cli import build_parser
from lineup.compiler import compile_lineup
from lineup.design_replay import compare_design, validate_experiment
from lineup.interpret import attach_interpretations
from lineup.schema import load_yaml, validate_json_schema


ROOT = Path(__file__).resolve().parents[1]


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.roles, self.models, self.lenses, self.overrides, self.experiment, self.sources = [
            load_yaml(ROOT / f"config/{key}.yaml") for key in
            ("roles", "models", "lenses", "overrides", "design-replay", "sources")
        ]
        self.mid = "gpt-6.3-astra"
        self.snap = {
            "date": self.experiment["observed_at"],
            "models": [{"id": self.mid, "name": "Astra"}],
            "variants": [{"id": f"{self.mid}@{eff}", "modelId": self.mid, "effort": eff}
                         for eff in ("xhigh", "max")],
            "benchmarks": [],
            "observations": [
                {"benchmarkId": "arena-webdev", "variantId": self.mid + "@max", "value": 50},
                {"benchmarkId": "frontier-design", "variantId": self.mid + "@xhigh", "value": 60},
            ],
        }
        self.models["models"][self.mid]["allowed_efforts"] = ["xhigh"]

    def compile(self):
        result = compile_lineup(self.snap, self.roles, self.models, self.lenses, self.overrides)
        self.assertEqual(validate_json_schema(result, ROOT / "schemas/lineup.schema.json"), [])
        return attach_interpretations(result, self.snap, self.roles)["lenses"]["unlimited"]["roles"]

    def test_inferred_effort_and_percentiles_are_explicit(self):
        role = self.compile()["design"]
        c = role["candidates"][0]
        self.assertEqual(c["coverage_pct"], 50)
        self.assertEqual(c["direct_coverage_pct"], 25)
        self.assertEqual(c["inferred_coverage_pct"], 25)
        self.assertEqual(c["inferred_from"], {"arena-webdev": "max"})
        self.assertEqual(c["configuration_coverage_pct"], 0)
        self.assertEqual(c["design_workflow"]["recommended_skills"], [])
        points = " ".join(role["interpretation"]["evidence_points"])
        self.assertIn("percentile rank", points)
        self.assertIn("@max (inferred for xhigh)", points)
        self.assertNotIn("100%", points)

    def test_exact_configuration_requires_explicit_skill_list_harness_and_effort(self):
        for obs in self.snap["observations"]:
            obs["configuration"] = {"harness": "Codex CLI", "skills": []}
        def exact():
            return self.compile()["design"]["candidates"][0]["configuration_coverage_pct"]
        self.assertEqual(exact(), 25)
        direct = self.snap["observations"][1]
        direct["configuration"]["harness"] = "Another harness"
        self.assertEqual(exact(), 0)
        direct["configuration"] = {"harness": "Codex CLI"}
        self.assertEqual(exact(), 0)
        direct["configuration"]["skills"] = ["taste-skill@2.5"]
        workflow = self.roles["design_workflows"][self.mid]
        workflow["recommended_skills"] = ["taste-skill@2.6"]
        self.assertEqual(exact(), 0)
        direct["configuration"]["skills"] = ["taste-skill@2.6"]
        self.assertEqual(exact(), 25)
        workflow["effort"] = "max"
        self.assertEqual(exact(), 0)

    def test_advisory_workflow_never_changes_score_or_eligibility(self):
        first = self.compile()
        self.assertEqual(sum(name.startswith("design-") for name in first), 7)
        self.assertEqual(first["design-vector"]["candidates"], [])
        before = first["design"]["candidates"][0]
        del self.roles["design_workflows"][self.mid]
        after = self.compile()["design"]["candidates"][0]
        self.assertNotIn("design_workflow", after)
        self.assertIsNone(after["configuration_coverage_pct"])
        self.assertEqual(before["role_score"], after["role_score"])

    def test_shadow_replay_is_dated_and_does_not_unlock_efforts(self):
        original = copy.deepcopy(self.snap)
        args = (self.experiment, self.roles, self.models, self.lenses, self.overrides)
        report = compare_design(self.snap, *args)
        self.assertEqual(self.snap, original)
        self.assertEqual(report["baseline"]["unlimited"]["design-vector"], [])
        vector = report["proposed"]["unlimited"]["design-vector"][0]
        self.assertEqual(vector["effort"], "xhigh")
        self.assertEqual(vector["inferred_from"], {"rapidata-svg": "unknown"})
        self.assertIn("kimi-k3.1-pro", report["unmapped_models"])
        self.snap["date"] = "2025-01-01"
        self.assertIn("skipped", compare_design(self.snap, *args))

    def test_candidate_weight_guard(self):
        validate_experiment(self.experiment, self.roles, self.sources)
        self.roles["roles"]["design"]["weights"] = self.experiment["weights"]["design"]
        with self.assertRaisesRegex(ValueError, "Candidate board"):
            validate_experiment(self.experiment, self.roles, self.sources)

    def test_cli_wiring(self):
        parser = build_parser()
        self.assertTrue(callable(parser.parse_args(["eval-design", "catalog"]).func))
        self.assertTrue(callable(parser.parse_args(["design-replay"]).func))
