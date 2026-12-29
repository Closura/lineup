"""Unit tests for README autogen, transparent wordmarks, and static site data bundle."""
from __future__ import annotations

import copy
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from lineup.readme_gen import (
    render_lens_table_svg,
    render_staging_table_svg,
    render_tables_markdown,
    render_wordmark_svg,
)
from lineup.schema import load_json, load_yaml
from lineup.site_gen import compute_channel_diffs, write_site_bundle

REPO_ROOT = Path(__file__).resolve().parent.parent


class SiteAndReadmeTests(unittest.TestCase):
    def test_role_directory_matches_config_and_exports_in_every_lens(self):
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")["roles"]
        bundle = load_json(REPO_ROOT / "site/data/lineup-bundle.json")
        lineup = load_json(REPO_ROOT / "profiles/lineup.json")
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(bundle["roles_meta"]["roles"], roles)
        for name in ("lawyer", "physicist", "mathematician"):
            self.assertEqual(roles[name]["layer"], "B")
            self.assertEqual(sum(roles[name]["weights"].values()), 100)
        for name in roles:
            self.assertIn(f"`@{name}`", readme)
            self.assertTrue(bundle["roles_meta"]["subtitles"][name])
        for lens, data in lineup["lenses"].items():
            with self.subTest(lens=lens):
                exported = load_json(REPO_ROOT / f"profiles/by-lens/{lens}.json")
                self.assertEqual(list(data["roles"]), list(roles))
                self.assertEqual(data["roles"], exported["roles"])
                self.assertEqual(data["roles"], bundle["channels"]["master"]["lenses"][lens]["roles"])

    @unittest.skipUnless(shutil.which("node"), "JavaScript runtime required for explorer search")
    def test_explorer_filters_and_inspects_specialists(self):
        script = """
        const fs = require("fs");
        const assert = require("node:assert/strict");
        const window = {};
        eval(fs.readFileSync("site/data/bundle.js", "utf8"));
        eval(fs.readFileSync("site/app.js", "utf8").replace("  boot();", `
          state.bundle = window.__LINEUP_BUNDLE__;
          state.layer = "B";
          for (const [query, role] of [["@Lawyer", "lawyer"], ["legal", "lawyer"],
              ["Physics", "physicist"], ["proofs", "mathematician"]]) {
            state.search = query;
            const html = renderLineupView();
            assert.equal(state.selectedRole, role);
            assert.ok(html.includes('class="inspector-role">@' + role + '</h3>'));
            assert.ok(!html.includes('data-role="advisor"'));
          }
          state.search = "unmatched query";
          assert.ok(!renderLineupView().includes('id="role-inspector"'));
          state.search = "physicist";
          state.selectedRole = "physicist";
          state.lens = "unlimited";
          state.selectedCandidateIdx = 1;
          const candidates = activeLensData().roles.physicist.candidates;
          // Exercise a second rank even when a future snapshot has fewer picks.
          if (candidates.length < 2) candidates.push(...activeLensData().roles.advisor.candidates);
          activeLensData().roles.physicist.hysteresis_hold = true;
          candidates[0].role_score = 93.7;
          candidates[1] = {...candidates[1], model_id: "challenger", role_score: 95.3};
          assert.ok(renderLineupView().includes(">held -1.6</span>"));
          candidates[1].role_score = 93.72;
          assert.ok(renderLineupView().includes(">held -0.02</span>"));
          const payload = () => renderLineupView().split('id="copy-consume-btn" data-copy-raw="')[1]
            .split('"')[0].replaceAll('&quot;', '"');
          state.consumeMode = "json";
          const pick = JSON.parse(payload());
          assert.equal(pick.model_id, candidates[1].model_id);
          assert.equal(pick.effort, candidates[1].effort);
          state.consumeMode = "humans";
          for (const [lang, fragment] of [["curl", "candidates[1]"], ["ts", "candidates?.[1]"],
                                         ["py", "candidates[1]"]]) {
            state.consumeLang = lang;
            assert.ok(payload().includes(fragment));
          }
          state.consumeMode = "agents";
          assert.ok(payload().includes("candidates[1]"));
        `));
        """
        subprocess.run(["node", "-e", script], cwd=REPO_ROOT, check=True)

    def test_readme_markdown_uses_rendered_svg_tables_disclosures_and_zero_em_dashes(self):
        lineup = load_json(REPO_ROOT / "profiles/lineup.json")
        md = render_tables_markdown(lineup, repo_root=REPO_ROOT)
        self.assertIn("### Standard Developer Subscriptions (`subs-standard`)", md)
        self.assertIn("assets/table-subs-standard-dark.svg", md)
        self.assertIn("assets/table-subs-standard-light.svg", md)
        self.assertIn("assets/table-unlimited-dark.svg", md)
        self.assertIn("assets/table-fast-dark.svg", md)
        self.assertIn("assets/table-staging-dark.svg", md)
        self.assertIn("<details>", md)
        self.assertIn("Unlimited (Cost & Time Blind)", md)
        self.assertIn("Fast (Low Latency)", md)
        self.assertIn("API Pay-As-You-Go", md)
        self.assertIn("Free Tier ($0)", md)
        self.assertIn("Staging Queue", md)
        self.assertIn("Analyst Notes", md)
        self.assertIn("Raw JSON (master)", md)
        self.assertNotIn("Plaintext Markdown Tables", md)
        self.assertIn("`@vision`", md)
        self.assertIn("Historical Replay Scorecard", md)
        self.assertNotIn("—", md)

    def test_tables_show_inferred_coverage_and_retained_picks(self):
        lineup = load_json(REPO_ROOT / "profiles/lineup.json")
        role = lineup["lenses"]["subs-standard"]["roles"]["mathematician"]
        role["hysteresis_hold"] = True
        role["candidates"] = [
            dict(model_id="first", effort="medium", role_score=93.7,
                 direct_coverage_pct=0, inferred_coverage_pct=65),
            dict(model_id="second", effort="high", role_score=95.3),
        ]
        for theme in ("light", "dark"):
            svg = render_lens_table_svg(lineup, "subs-standard", theme)
            row = svg.split(">@mathematician</text>")[1].split(">@design</text>")[0]
            self.assertIn(">0% direct · 65% inferred</text>", row)
            self.assertIn(">held -1.6</text>", row)
            self.assertNotIn(">tie</text>", row)
        role["candidates"][1]["role_score"] = 93.72
        svg = render_lens_table_svg(lineup, "subs-standard", "light")
        self.assertIn(">held -0.02</text>", svg.split(">@mathematician</text>")[1].split(">@design</text>")[0])

    def test_rendered_svg_tables_are_valid_xml_with_lab_logos_and_readable_staging_names(self):
        lineup = load_json(REPO_ROOT / "profiles/lineup.json")
        for lname in ("subs-standard", "unlimited", "fast", "api-payg", "free-tier"):
            for theme in ("light", "dark"):
                svg = render_lens_table_svg(lineup, lname, theme)
                root = ET.fromstring(svg)
                self.assertTrue(root.tag.endswith("svg"))
                self.assertIn("@advisor", svg)
                self.assertIn("@vision", svg)
                self.assertIn("@lawyer", svg)
                self.assertIn("@physicist", svg)
                self.assertIn("@mathematician", svg)
                self.assertNotIn("—", svg)
        for theme in ("light", "dark"):
            stg_svg = render_staging_table_svg(lineup, theme)
            root = ET.fromstring(stg_svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertNotIn("—", stg_svg)
            for s in lineup.get("staging_candidates", [])[:6]:
                if s.get("name"):
                    self.assertIn(s["name"][:24], stg_svg)

    def test_wordmark_svgs_render_transparent_for_light_and_dark_themes(self):
        light = render_wordmark_svg("light")
        dark = render_wordmark_svg("dark")
        self.assertIn("<svg ", light)
        self.assertIn("#171716", light)
        self.assertIn("#2546a8", light)
        self.assertNotIn("<rect", light)
        self.assertIn("#f0f6fc", dark)
        self.assertIn("#95a8f7", dark)
        self.assertNotIn("<rect", dark)
        self.assertNotIn("—", light)
        self.assertNotIn("—", dark)

    def test_channel_diffs_detects_master_ahead_of_accepted(self):
        master = load_json(REPO_ROOT / "profiles/lineup.json")
        accepted = copy.deepcopy(master)
        accepted["lenses"]["subs-standard"]["roles"]["advisor"]["candidates"][0]["model_id"] = "claude-opus-5.5"
        diffs = compute_channel_diffs(master, accepted)
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0]["lens"], "subs-standard")
        self.assertEqual(diffs[0]["role"], "advisor")
        self.assertEqual(diffs[0]["accepted"]["model_id"], "claude-opus-5.5")

    def test_site_bundle_write_escapes_script_tags_and_preserves_timestamp_on_noop(self):
        master = load_json(REPO_ROOT / "profiles/lineup.json")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "config").mkdir()
            (root / "profiles").mkdir()
            (root / "dossiers").mkdir()
            (root / "data").mkdir()
            for fname in ("roles.yaml", "lenses.yaml", "sources.yaml", "overrides.yaml"):
                (root / "config" / fname).write_text(
                    (REPO_ROOT / "config" / fname).read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
            (root / "dossiers/test-model.yaml").write_text(
                "model_id: test-model\nevidence:\n  - title: '</script><script>alert(1)</script>'\n    url: https://example.com\n    source_id: hacker-news\n    published_at: '2026-12-20'\n    sentiment: 0.1\n    summary: test\n    caution_flags: []\n",
                encoding="utf-8",
            )
            b1 = write_site_bundle(root, master_lineup=master, accepted_lineup=master, include_git_accepted=False)
            js_text = (root / "site/data/bundle.js").read_text(encoding="utf-8")
            self.assertNotIn("</script>", js_text)
            self.assertIn("<\\/script>", js_text)

            master_later = copy.deepcopy(master)
            master_later["generated_at"] = "2099-01-01T00:00:00Z"
            b2 = write_site_bundle(root, master_lineup=master_later, accepted_lineup=master, include_git_accepted=False)
            self.assertEqual(b2["generated_at"], b1["generated_at"])

    def test_repo_readme_and_site_assets_have_zero_em_dashes_and_no_ops_bragging(self):
        for rel in (
            "README.md",
            "AGENTS.md",
            "CONTRIBUTING.md",
            "SECURITY.md",
            "config/models.yaml",
            "data/interpretations.json",
            "site/index.html",
            "site/styles.css",
            "site/app.js",
        ):
            p = REPO_ROOT / rel
            if not p.exists():
                continue
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("—", txt, msg=f"Em dash found in {rel}")
        for rel in ("README.md", "site/index.html"):
            txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("2-node HA", txt, msg=f"Internal ops detail leaked in {rel}")


if __name__ == "__main__":
    unittest.main()
