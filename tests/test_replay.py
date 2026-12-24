"""Tests for anonymized historical replay and 3A/3B/3C synthesis modes."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock
import urllib.error

from lineup.compiler import index_snapshot
from lineup.replay import run_historical_replay
from lineup.schema import load_yaml
from lineup.synthesis import anonymize_candidates, compute_qualitative_signal, default_openai_compat_llm
from tests.test_compiler import _mini_snapshot

REPO_ROOT = Path(__file__).resolve().parent.parent


class ReplayAndSynthesisTests(unittest.TestCase):
    def test_anonymize_strips_brand_and_model_tokens(self):
        cands = [
            {
                "model_id": "claude-opus-5.5",
                "family": "claude",
                "effort": "high",
                "role_score": 92.0,
                "coverage_pct": 100.0,
                "effective_cents_per_turn": 0.65,
                "minutes_per_turn": 1.5,
                "tool_error_pct": 0.4,
            },
            {
                "model_id": "gemini-4-neon",
                "family": "gemini",
                "effort": "high",
                "role_score": 89.0,
                "coverage_pct": 100.0,
                "effective_cents_per_turn": 0.83,
                "minutes_per_turn": 1.8,
                "tool_error_pct": 0.5,
            },
        ]
        dossiers = {
            "claude-opus-5.5": {
                "evidence": [
                    {
                        "source_id": "theo-t3gg",
                        "tier": "accepted",
                        "sentiment": 0.8,
                        "summary": "Anthropic Claude Opus 5.5 beats Gemini Neon on complex refactors.",
                        "caution_flags": ["Claude verbosity on small edits"],
                    }
                ]
            }
        }
        anon, mapping = anonymize_candidates(cands, dossiers)
        blob = json.dumps(anon).lower()
        for forbidden in ("claude", "anthropic", "opus", "gemini", "neon", "google"):
            self.assertNotIn(forbidden, blob)
        self.assertEqual(mapping["candidate_01"], ("claude-opus-5.5", "high"))
        self.assertEqual(mapping["candidate_02"], ("gemini-4-neon", "high"))

    def test_candidate_tier_sources_receive_zero_weight(self):
        dossier = {
            "evidence": [
                {"source_id": "reddit-localllama", "tier": "candidate", "sentiment": -1.0, "caution_flags": ["hype"]},
            ]
        }
        nudge, flags = compute_qualitative_signal(dossier, {"reddit-localllama": 0.0}, max_nudge_pts=3.0)
        self.assertEqual(nudge, 0.0)
        self.assertEqual(flags, [])

    def test_as_of_date_excludes_future_models(self):
        idx = index_snapshot(_mini_snapshot(), as_of_date="2026-11-01")
        self.assertIn("claude-opus-5.5", idx["models"])
        self.assertNotIn("gemini-4-neon", idx["models"])
        self.assertNotIn("deepseek-v4.1-flash-1214", idx["models"])

    def test_3b_preserves_hysteresis_when_no_qualitative_signal(self):
        from lineup.synthesis import apply_synthesis_mode

        lineup = {
            "synthesis_mode": "3A",
            "lenses": {
                "subs-standard": {
                    "roles": {
                        "daily": {
                            "hysteresis_hold": True,
                            "candidates": [
                                {"model_id": "incumbent", "effort": "high", "role_score": 85.0, "effective_cents_per_turn": 1.0},
                                {"model_id": "challenger", "effort": "high", "role_score": 86.2, "effective_cents_per_turn": 1.0},
                            ],
                        }
                    }
                }
            },
        }
        out = apply_synthesis_mode(lineup, {}, {}, mode="3B")
        cands = out["lenses"]["subs-standard"]["roles"]["daily"]["candidates"]
        self.assertEqual(cands[0]["model_id"], "incumbent")

    def test_replay_runs_3a_3b_and_blind_3c(self):
        roles = load_yaml(REPO_ROOT / "config/roles.yaml")
        models = load_yaml(REPO_ROOT / "config/models.yaml")
        lenses = load_yaml(REPO_ROOT / "config/lenses.yaml")
        overrides = load_yaml(REPO_ROOT / "config/overrides.yaml")

        seen_prompts = []

        def fake_blind_llm(prompt: str) -> str:
            seen_prompts.append(prompt)
            data = json.loads(prompt)
            # Rank purely by role_score + qualitative sentiment from anonymized payload.
            ordered = sorted(
                data["candidates"],
                key=lambda c: c["role_score"] + sum(ev.get("sentiment", 0) for ev in c.get("qualitative_evidence") or []),
                reverse=True,
            )
            return json.dumps({"ordered_aliases": [c["alias"] for c in ordered], "rationale": "blind test"})

        dossiers = {
            "gemini-4-neon": {
                "evidence": [
                    {
                        "source_id": "theo-t3gg",
                        "tier": "accepted",
                        "published_at": "2026-11-20",
                        "sentiment": 0.9,
                        "summary": "Gemini 4 Neon is super sharp on daily tasks.",
                        "caution_flags": [],
                    }
                ]
            }
        }
        report = run_historical_replay(
            _mini_snapshot(),
            roles,
            models,
            lenses,
            overrides,
            dossiers=dossiers,
            source_weights={"theo-t3gg": 1.0},
            modes=("3A", "3B", "3C"),
            lens="subs-standard",
            limit=3,
            curated_only=True,
            llm_caller=fake_blind_llm,
        )
        self.assertEqual(report["releases_tested"], 3)
        self.assertEqual(set(report["summary"].keys()), {"3A", "3B", "3C"})
        self.assertTrue(len(seen_prompts) > 0)
        for p in seen_prompts:
            self.assertNotIn("claude-opus-5.5", p.lower())
            self.assertNotIn("gemini-4-neon", p.lower())

    def test_llm_caller_retries_on_429(self):
        calls = {"n": 0}

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"choices": [{"message": {"content": '{"ordered_aliases": ["candidate_01"]}'}}]}).encode()

        def fake_urlopen(req, timeout=45.0):
            calls["n"] += 1
            if calls["n"] == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
            return _FakeResp()

        with mock.patch.dict("os.environ", {"LINEUP_LLM_BASE_URL": "http://example.test/v1", "LINEUP_LLM_MODEL": "m1"}):
            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen), mock.patch("time.sleep"):
                res = default_openai_compat_llm("rank")
        self.assertEqual(calls["n"], 2)
        self.assertIn("candidate_01", res)


if __name__ == "__main__":
    unittest.main()
