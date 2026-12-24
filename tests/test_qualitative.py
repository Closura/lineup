"""Tests for qualitative dossier ingestion, 3B/3C hysteresis guards, and watcher YouTube HTML fallback."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "watcher"))

from lineup.qualitative import _matches_model_text, _merge_dossier_file
from lineup.synthesis import apply_synthesis_mode
from lineup_watcher import extract_source_signature


def _sample_hysteresis_lineup() -> dict:
    return {
        "synthesis_mode": "3A",
        "lenses": {
            "subs-standard": {
                "roles": {
                    "daily": {
                        "summary": "Daily coding",
                        "hysteresis_hold": True,
                        "candidates": [
                            {
                                "model_id": "model-incumbent",
                                "family": "labA",
                                "effort": "high",
                                "role_score": 88.0,
                                "coverage_pct": 95.0,
                                "effective_cents_per_turn": 2.0,
                            },
                            {
                                "model_id": "model-challenger",
                                "family": "labB",
                                "effort": "high",
                                "role_score": 89.2,
                                "coverage_pct": 90.0,
                                "effective_cents_per_turn": 2.0,
                            },
                        ],
                    }
                }
            }
        },
    }


class TestQualitativeAndGuards(unittest.TestCase):
    def test_3c_hysteresis_guard_blocks_ungrounded_swap(self) -> None:
        lineup = _sample_hysteresis_lineup()

        # Mock LLM tries to put challenger #1 even though there is zero qualitative evidence.
        def fake_llm(_prompt: str) -> str:
            return json.dumps({"ordered_aliases": ["candidate_02", "candidate_01"], "rationale": "slightly higher score"})

        out = apply_synthesis_mode(lineup, {}, {}, mode="3C", llm_caller=fake_llm)
        top = out["lenses"]["subs-standard"]["roles"]["daily"]["candidates"][0]
        self.assertEqual(top["model_id"], "model-incumbent")

    def test_3c_hysteresis_guard_allows_swap_with_strong_qualitative_signal(self) -> None:
        lineup = _sample_hysteresis_lineup()
        dossiers = {
            "model-challenger": {
                "evidence": [
                    {
                        "source_id": "theo-t3gg",
                        "tier": "accepted",
                        "sentiment": 0.9,
                        "summary": "Real-world coding breakthrough",
                        "caution_flags": [],
                    }
                ]
            }
        }

        def fake_llm(_prompt: str) -> str:
            return json.dumps({"ordered_aliases": ["candidate_02", "candidate_01"], "rationale": "strong real-world praise"})

        out = apply_synthesis_mode(
            lineup,
            dossiers,
            {"theo-t3gg": 1.0},
            mode="3C",
            llm_caller=fake_llm,
        )
        top = out["lenses"]["subs-standard"]["roles"]["daily"]["candidates"][0]
        self.assertEqual(top["model_id"], "model-challenger")

    def test_3b_respects_hysteresis_on_tiny_nudge(self) -> None:
        lineup = _sample_hysteresis_lineup()
        # Small +0.15 pt nudge leaves challenger at 89.35 (still < +2.0 over 88.0 incumbent).
        dossiers = {
            "model-challenger": {
                "evidence": [
                    {"source_id": "hacker-news", "tier": "provisional", "sentiment": 0.05, "summary": "mildly positive"}
                ]
            }
        }
        out = apply_synthesis_mode(lineup, dossiers, {"hacker-news": 0.4}, mode="3B", max_nudge_pts=3.0)
        top = out["lenses"]["subs-standard"]["roles"]["daily"]["candidates"][0]
        self.assertEqual(top["model_id"], "model-incumbent")

    def test_merge_dossier_preserves_manual_entries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "gemini-4-neon.yaml"
            _merge_dossier_file(
                p,
                "gemini-4-neon",
                [
                    {
                        "source_id": "adam-holter",
                        "tier": "accepted",
                        "published_at": "2026-11-20",
                        "url": "https://mypriors.com/notes/neon",
                        "title": "Manual note",
                        "sentiment": 0.8,
                        "summary": "Pinned manual note",
                        "caution_flags": [],
                        "manual": True,
                    }
                ],
            )
            added, total = _merge_dossier_file(
                p,
                "gemini-4-neon",
                [
                    {
                        "source_id": "adam-holter",
                        "tier": "accepted",
                        "published_at": "2026-11-20",
                        "url": "https://mypriors.com/notes/neon",
                        "title": "Auto overwrite attempt",
                        "sentiment": -0.5,
                        "summary": "Should not overwrite manual",
                        "caution_flags": [],
                    },
                    {
                        "source_id": "theo-t3gg",
                        "tier": "accepted",
                        "published_at": "2026-12-09",
                        "url": "https://www.youtube.com/watch?v=fpjDwg-1ATA",
                        "title": "I think I'm addicted to Neon",
                        "sentiment": 0.9,
                        "summary": "Strong coding praise",
                        "caution_flags": [],
                    },
                ],
            )
            self.assertEqual(added, 1)
            self.assertEqual(total, 2)
            text = p.read_text(encoding="utf-8")
            self.assertIn("Pinned manual note", text)
            self.assertNotIn("Should not overwrite manual", text)

    def test_matches_model_text(self) -> None:
        self.assertTrue(_matches_model_text("I think I'm addicted to Neon (Gemini)", "gemini-4-neon", "Gemini 4 Neon"))
        self.assertTrue(_matches_model_text("Opus 5.5 is back on top? Claude 5.5", "claude-opus-5.5", "Opus 5.5"))
        self.assertFalse(_matches_model_text("Opus 5.6 is back on top? Claude", "claude-opus-5.5", "Opus 5.5"))
        self.assertFalse(_matches_model_text("GPT-6.2 Astra review", "gpt-6.3-astra", "GPT-6.3 Astra"))
        self.assertFalse(_matches_model_text("Neon Postgres database release", "gemini-4-neon", "Gemini 4 Neon"))

    def test_3b_and_3c_protect_leading_incumbent_when_hysteresis_hold_false(self) -> None:
        lineup = {
            "synthesis_mode": "3A",
            "lenses": {
                "subs-standard": {
                    "roles": {
                        "daily": {
                            "summary": "Daily coding",
                            "hysteresis_hold": False,
                            "incumbent_present": True,
                            "candidates": [
                                {
                                    "model_id": "model-incumbent",
                                    "family": "labA",
                                    "effort": "high",
                                    "role_score": 90.0,
                                    "coverage_pct": 95.0,
                                    "effective_cents_per_turn": 2.0,
                                },
                                {
                                    "model_id": "model-challenger",
                                    "family": "labB",
                                    "effort": "high",
                                    "role_score": 89.5,
                                    "coverage_pct": 95.0,
                                    "effective_cents_per_turn": 2.0,
                                },
                            ],
                        }
                    }
                }
            },
        }
        # Small +0.75 nudge makes challenger 90.25 vs 90.0 (+0.25 < 2.0 min_score_gain) -> incumbent holds in 3B.
        dossiers = {
            "model-challenger": {
                "evidence": [{"source_id": "hacker-news", "tier": "provisional", "sentiment": 0.25, "summary": "mildly good"}]
            }
        }
        out_3b = apply_synthesis_mode(lineup, dossiers, {"hacker-news": 0.4}, mode="3B", max_nudge_pts=3.0)
        self.assertEqual(out_3b["lenses"]["subs-standard"]["roles"]["daily"]["candidates"][0]["model_id"], "model-incumbent")

        # Ungrounded 3C swap with zero dossiers must also preserve the leading incumbent.
        def swap_llm(_prompt: str) -> str:
            return json.dumps({"ordered_aliases": ["candidate_02", "candidate_01"]})

        out_3c = apply_synthesis_mode(lineup, {}, {}, mode="3C", llm_caller=swap_llm)
        self.assertEqual(out_3c["lenses"]["subs-standard"]["roles"]["daily"]["candidates"][0]["model_id"], "model-incumbent")

    def test_3c_multi_effort_same_model_distinct_aliases(self) -> None:
        from lineup.synthesis import anonymize_candidates

        cands = [
            {"model_id": "gemini-4-neon", "family": "google", "effort": "low", "role_score": 80.0, "coverage_pct": 90.0},
            {"model_id": "gemini-4-neon", "family": "google", "effort": "high", "role_score": 92.0, "coverage_pct": 95.0},
        ]
        rows, alias_map = anonymize_candidates(cands, {})
        self.assertEqual(len({r["alias"] for r in rows}), 2)
        self.assertEqual(alias_map[rows[0]["alias"]], ("gemini-4-neon", "low"))
        self.assertEqual(alias_map[rows[1]["alias"]], ("gemini-4-neon", "high"))

    def test_merge_dossier_never_downgrades_llm_with_heuristic(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "claude-opus-5.6.yaml"
            _merge_dossier_file(
                p,
                "claude-opus-5.6",
                [
                    {
                        "source_id": "hacker-news",
                        "tier": "provisional",
                        "published_at": "2026-12-22",
                        "url": "https://news.ycombinator.com/item?id=51000903",
                        "title": "Safeguards thread",
                        "sentiment": -0.86,
                        "summary": "High-quality LLM summary of refusal complaints.",
                        "caution_flags": ["false_positives", "refusals"],
                        "extractor": "llm",
                    }
                ],
            )
            _merge_dossier_file(
                p,
                "claude-opus-5.6",
                [
                    {
                        "source_id": "hacker-news",
                        "tier": "provisional",
                        "published_at": "2026-12-22",
                        "url": "https://news.ycombinator.com/item?id=51000903",
                        "title": "Safeguards thread",
                        "sentiment": 0.0,
                        "summary": "Noisy heuristic snippet",
                        "caution_flags": [],
                        "extractor": "heuristic",
                    }
                ],
            )
            text = p.read_text(encoding="utf-8")
            self.assertIn("High-quality LLM summary", text)
            self.assertNotIn("Noisy heuristic snippet", text)

    def test_watcher_youtube_html_fallback_signature(self) -> None:
        html1 = b'<!doctype html><html><script>var ytInitialData={"contentId":"ezKv7ToxU60","contentId":"fpjDwg-1ATA"};</script></html>'
        html2 = b'<!doctype html><html><script>var ytInitialData={"contentId":"NEWVID12345","contentId":"ezKv7ToxU60"};</script></html>'
        sig1 = extract_source_signature("youtube_rss", html1)
        sig2 = extract_source_signature("youtube_rss", html2)
        self.assertNotEqual(sig1, sig2)


if __name__ == "__main__":
    unittest.main()
