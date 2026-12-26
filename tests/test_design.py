"""Design role, provenance and replay regression tests."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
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

    def test_unspecified_effort_is_inferred_even_on_matching_variant(self):
        for obs in self.snap["observations"]:
            obs.update(note="effort unspecified; attributed to " + obs["variantId"].split("@")[1],
                       configuration={"harness": "Codex CLI", "skills": []})
        role = self.compile()["design"]
        candidate = role["candidates"][0]
        self.assertEqual(candidate["direct_coverage_pct"], 0)
        self.assertEqual(candidate["inferred_coverage_pct"], 50)
        self.assertEqual(candidate["configuration_coverage_pct"], 0)
        self.assertEqual(set(candidate["inferred_from"].values()), {"unknown"})
        self.assertIn("effort unknown", role["interpretation"]["evidence_points"][0])

    def test_replay_respects_release_date_and_compares_displaced_boards(self):
        self.snap["models"][0]["releaseDate"] = "2027-01-01"
        report = compare_design(self.snap, self.experiment, self.roles, self.models, self.lenses, self.overrides)
        for mode in ("baseline", "proposed"):
            self.assertFalse(any(report[mode]["unlimited"].values()))
        overlap = {tuple(row["boards"]): row["shared_models"] for row in report["overlap"]}
        self.assertEqual(overlap["arena-webdev-html", "designarena-html"], 0)

    def test_unknown_board_scores_do_not_favor_medium(self):
        scores = []
        for effort in ("low", "medium", "xhigh", "max"):
            self.models["models"][self.mid]["allowed_efforts"] = [effort]
            self.snap["variants"] = [{"id": self.mid + "@" + effort, "modelId": self.mid, "effort": effort}]
            report = compare_design(self.snap, self.experiment, self.roles, self.models, self.lenses, self.overrides)
            scores.append(report["proposed"]["unlimited"]["design-vector"][0]["role_score"])
        self.assertEqual(len(set(scores)), 1)

    def test_cli_wiring(self):
        parser = build_parser()
        self.assertTrue(callable(parser.parse_args(["eval-design", "catalog"]).func))
        self.assertTrue(callable(parser.parse_args(["design-replay"]).func))

    @unittest.skipUnless(shutil.which("node"), "JavaScript runtime required for explorer examples")
    def test_exported_snippets_handle_pending_vector_role(self):
        # Exercise the explorer's copy action with the published empty role.
        script = """
        const src = require("fs").readFileSync("site/app.js", "utf8");
        eval(src.replace("  boot();", `
          const examples = {};
          for (const lang of ["py", "ts", "curl"]) {
            state.consumeLang = lang;
            examples[lang] = buildConsumePayload("design-vector", null, null, true).raw;
          }
          state.consumeMode = "json";
          examples.json = buildConsumePayload("design-vector", null, null, true).raw;
          console.log(JSON.stringify(examples));
        `));
        """
        examples = json.loads(subprocess.check_output(["node", "-e", script], cwd=ROOT))
        self.assertEqual(json.loads(examples["json"])["status"], "awaiting_validation")
        for lang in ("py", "ts", "curl"):
            self.assertIn("awaiting_validation", examples[lang])
        import urllib.request
        from unittest.mock import patch
        with (ROOT / "profiles/by-lens/subs-standard.json").open() as profile:
            with patch.object(urllib.request, "urlopen", return_value=profile):
                scope = {}
                exec(examples["py"], scope)
                self.assertIsNone(scope["pick"])
