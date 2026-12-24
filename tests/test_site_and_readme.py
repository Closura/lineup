"""Unit tests for README autogen, live header SVGs, and static site data bundle."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from lineup.readme_gen import render_header_svg, render_tables_markdown
from lineup.schema import load_json
from lineup.site_gen import build_site_bundle, compute_channel_diffs, write_site_bundle

REPO_ROOT = Path(__file__).resolve().parent.parent


class SiteAndReadmeTests(unittest.TestCase):
    def test_readme_markdown_uses_disclosures_and_zero_em_dashes(self):
        lineup = load_json(REPO_ROOT / "profiles/lineup.json")
        md = render_tables_markdown(lineup, repo_root=REPO_ROOT)
        self.assertIn("### Standard Developer Subscriptions (`subs-standard`)", md)
        self.assertIn("<details>", md)
        self.assertIn("API Pay-As-You-Go", md)
        self.assertIn("Free Tier ($0)", md)
        self.assertIn("Staging Queue", md)
        self.assertIn("Historical Replay Scorecard", md)
        self.assertNotIn("—", md)

    def test_header_svgs_render_for_light_and_dark_themes(self):
        lineup = load_json(REPO_ROOT / "profiles/lineup.json")
        light = render_header_svg(lineup, "light")
        dark = render_header_svg(lineup, "dark")
        self.assertIn("<svg ", light)
        self.assertIn("#fbfbf9", light)
        self.assertIn(lineup["snapshot_date"], light)
        self.assertIn("#0d0c0b", dark)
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
            # Semantic payload identical -> preserves prior generated_at for zero-churn CI.
            self.assertEqual(b2["generated_at"], b1["generated_at"])

    def test_repo_readme_and_site_assets_have_zero_em_dashes(self):
        for rel in ("README.md", "site/index.html", "site/styles.css", "site/app.js"):
            txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("—", txt, msg=f"Em dash found in {rel}")


if __name__ == "__main__":
    unittest.main()
