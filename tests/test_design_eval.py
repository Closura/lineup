"""Exercise the blind review CLI with local copies of rendered preview images."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from lineup.design_eval import add_parser


ROOT = Path(__file__).resolve().parents[1]


class DesignEvalTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.runs = self.base / "runs.json"
        self.pack = self.base / "pack"
        self.review = self.pack / "review"
        self.parser = argparse.ArgumentParser()
        add_parser(self.parser.add_subparsers(required=True))
        self.rows = []
        for i, theme in enumerate(("light", "dark")):
            name = f"unblind-me-{i}.png"
            shutil.copyfile(ROOT / f"assets/preview-{theme}.png", self.base / name)
            self.rows.append({
                "brief": "dashboard", "model": "candidate-X", "effort": "high",
                "harness": "studio-v1", "workflow": "plain", "artifact": name,
                "cost_usd": i / 10, "latency_s": i + 1,
            })

    def cli(self, *args, expected=0, error=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            parsed = self.parser.parse_args(["eval-design", *map(str, args)])
            self.assertEqual(parsed.func(parsed), expected, stderr.getvalue())
        self.assertNotIn(str(self.base), stderr.getvalue() + stdout.getvalue())
        if error:
            self.assertIn(error, stderr.getvalue())
        return stdout.getvalue()

    def prepare(self, expected=0):
        self.runs.write_text(json.dumps(self.rows))
        self.cli("pack", "--runs", self.runs, "--out", self.pack, expected=expected)

    def ballot(self, reviewer):
        ballot = json.loads((self.review / "ballot.json").read_text())
        ballot["reviewer"] = reviewer
        for index, ratings in enumerate(ballot["scores"].values()):
            ratings.update(dict.fromkeys(ratings, 2 + 2 * index))
        ballot["preferred"]["dashboard"] = next(iter(ballot["scores"]))
        return ballot

    def report(self, *ballots, expected=0):
        paths = []
        for i, ballot in enumerate(ballots):
            path = self.base / f"{i}.json"
            path.write_text(json.dumps(ballot))
            paths.append(path)
        self.cli("report", "--pack", self.pack, "--ballots", *paths, expected=expected)

    def test_catalog_and_blind_pack(self):
        catalog = json.loads(self.cli("catalog"))
        self.assertEqual(len(catalog["briefs"]), 10)
        self.assertEqual(set(catalog["workflows"]), {"plain", "frontend-design", "taste", "private"})
        skill = self.base / "hidden-name.md"
        skill.write_text("confidential content")
        self.rows[0].update(workflow="private", skill=skill.name, extra="discard-me")
        self.prepare()
        metadata = "".join(p.read_text() for p in self.review.glob("*.json"))
        key = (self.pack / "key.json").read_text()
        for forbidden in ("unblind-me", str(self.base), "hidden-name", "discard-me", "confidential content"):
            self.assertNotIn(forbidden, metadata + key)
        for forbidden in ("candidate-X", "studio-v1", "private", "cost_usd", "skill_sha256"):
            self.assertNotIn(forbidden, metadata)
        self.assertEqual(self.pack.stat().st_mode & 0o077, 0)
        ids = json.loads(key)
        self.assertEqual(len(ids), 2)
        for token in ids:
            self.assertRegex(token, r"^[0-9a-f]{24}$")
            self.assertTrue((self.review / f"{token}.png").is_file())
        self.prepare(expected=1)
        self.pack = self.base / "fresh"
        self.prepare()
        self.assertTrue(set(ids).isdisjoint(json.loads((self.pack / "key.json").read_text())))

    def test_skill_pinning_and_workflow_separation(self):
        skill = self.base / "SKILL.md"
        skill.write_text("local skill revision")
        self.rows[0].update(workflow="taste", skill=skill.name)
        self.rows[1].update(workflow="frontend-design", skill=skill.name)
        self.prepare(expected=1)
        self.rows[0]["skill_sha256"] = "0" * 64
        self.prepare(expected=1)
        self.rows[0]["skill_sha256"] = hashlib.sha256(skill.read_bytes()).hexdigest()
        self.prepare()
        self.report(self.ballot("R1"))
        configs = json.loads((self.pack / "report.json").read_text())["configurations"]
        self.assertEqual({c["workflow"] for c in configs}, {"frontend-design", "taste"})
        self.assertTrue(all(c["repeat_sd"] is None for c in configs))
        self.assertEqual(sum(c["preference_count"] for c in configs), 1)

    def test_report_counts_runs_once_and_preserves_preferences(self):
        self.prepare()
        first, second = self.ballot("A"), self.ballot("B")
        second["preferred"]["dashboard"] = None
        self.report(first, second)
        result = json.loads((self.pack / "report.json").read_text())
        self.assertEqual(result["reviewers"], 2)
        self.assertTrue(result["balanced"])
        config, = result["configurations"]
        self.assertEqual(config["brief_counts"], {"dashboard": 2})
        self.assertEqual(config["mean_score"], 3)
        self.assertEqual(set(config["rubric_means"].values()), {3})
        self.assertEqual(config["repeat_sd"], 1)
        self.assertEqual(config["cost_usd_total"], 0.1)
        self.assertEqual(config["cost_usd_mean"], 0.05)
        self.assertEqual(config["latency_s_mean"], 1.5)
        self.assertEqual(config["preferences"], {"A": ["dashboard"], "B": []})
        self.report(first, expected=1)

    def test_invalid_ballots_and_changed_artifacts(self):
        self.rows[1]["brief"] = "mobile"
        self.prepare()
        ballot = self.ballot("A")
        self.report(ballot, ballot, expected=1)
        for score in (False, 0, 6, None, 2.5):
            invalid = self.ballot("A")
            next(iter(invalid["scores"].values()))["craft"] = score
            self.report(invalid, expected=1)
        missing = self.ballot("A")
        missing["scores"].popitem()
        self.report(missing, expected=1)
        ballot["preferred"]["mobile"] = ballot["preferred"]["dashboard"]
        self.report(ballot, expected=1)
        next(self.review.glob("*.png")).write_bytes(b"changed")
        clean = self.ballot("B")
        clean["preferred"]["dashboard"] = None
        self.report(clean, expected=1)
        self.assertFalse((self.pack / "report.json").exists())

    def test_repository_paths_rejected_even_through_symlinks(self):
        link = self.base / "checkout"
        link.symlink_to(ROOT, target_is_directory=True)
        self.rows[0]["artifact"] = "checkout/assets/preview-light.png"
        self.prepare(expected=1)
        self.rows[0]["artifact"] = "unblind-me-0.png"
        self.rows[0].update(workflow="private", skill="checkout/README.md")
        self.prepare(expected=1)
        self.rows.pop(0)
        self.runs.write_text(json.dumps(self.rows))
        self.cli("pack", "--runs", self.runs, "--out", link / "data/evals", expected=1,
                 error="outside Lineup checkouts")
        self.cli("pack", "--runs", link / "profiles/lineup.json", "--out", self.base / "p",
                 expected=1, error="outside Lineup checkouts")

    def test_effort_harness_and_model_are_distinct_configurations(self):
        for field in ("model", "effort", "harness"):
            with self.subTest(field=field):
                self.pack = self.base / field
                self.review = self.pack / "review"
                self.rows[1][field] = "another-value"
                self.prepare()
                self.report(self.ballot("A"))
                result = json.loads((self.pack / "report.json").read_text())
                self.assertEqual(len(result["configurations"]), 2)
                self.assertTrue(result["balanced"])
                self.rows[1][field] = self.rows[0][field]

    def test_bad_runs_cannot_create_a_pack(self):
        original = self.rows[0]
        (self.base / "invalid.png").write_text("unrendered output")
        for change in ({"cost_usd": -1}, {"latency_s": float("nan")}, {"model": ""},
                       {"artifact": "invalid.png"}, {"artifact": "missing.png"},
                       {"artifact": self.rows[1]["artifact"]}, {"workflow": "unknown"}):
            self.rows[0] = {**original, **change}
            self.prepare(expected=1)
            self.assertFalse(self.pack.exists())
