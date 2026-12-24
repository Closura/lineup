"""Unit tests for the 2-node HA external watcher."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "watcher"))

import lineup_watcher as lw  # noqa: E402


class WatcherTests(unittest.TestCase):
    def test_semantic_signatures_and_cross_node_fingerprint(self):
        or_a = json.dumps({"data": [{"id": "b/m2"}, {"id": "a/m1"}]}).encode()
        or_b = json.dumps({"data": [{"id": "a/m1"}, {"id": "b/m2"}]}).encode()
        self.assertEqual(
            lw.extract_source_signature("json_model_ids", or_a),
            lw.extract_source_signature("json_model_ids", or_b),
        )

        # Two independent HA nodes produce the exact same dedup fingerprint regardless of dict order.
        fp_a = lw.compute_change_fingerprint({"priors": "abc", "openrouter-models": "xyz"})
        fp_b = lw.compute_change_fingerprint({"openrouter-models": "xyz", "priors": "abc"})
        self.assertEqual(fp_a, fp_b)

    def test_first_run_primes_without_dispatch_then_dispatches_on_diff(self):
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "state.json"
            w = lw.LineupWatcher(
                repo="Closura/lineup",
                branch="master",
                state_path=state_path,
                token="fake-token",
                local_sources_path=REPO_ROOT / "config/sources.yaml",
                dry_run=True,
                node_id="node-a",
            )

            responses_run1 = {
                "commits/data-live": (200, b'{"sha":"111"}', "etag1", None),
                "openrouter.ai": (200, b'{"data":[{"id":"m1"}]}', "etag2", None),
                "youtube.com": (200, b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><entry><yt:videoId>v1</yt:videoId></entry></feed>', "etag3", None),
            }

            def fake_get_1(url, **kwargs):
                for k, v in responses_run1.items():
                    if k in url:
                        return v
                raise AssertionError(url)

            with mock.patch.object(lw, "http_get_conditional", side_effect=fake_get_1):
                r1 = w.poll_once()
            self.assertTrue(r1["first_run_primed"])
            self.assertFalse(r1["dispatched"])

            # Second run: Priors SHA changes -> must dispatch.
            responses_run2 = dict(responses_run1)
            responses_run2["commits/data-live"] = (200, b'{"sha":"222"}', "etag1b", None)
            responses_run2["openrouter.ai"] = (304, None, "etag2", None)
            responses_run2["youtube.com"] = (304, None, "etag3", None)

            def fake_get_2(url, **kwargs):
                for k, v in responses_run2.items():
                    if k in url:
                        return v
                raise AssertionError(url)

            with mock.patch.object(lw, "http_get_conditional", side_effect=fake_get_2):
                r2 = w.poll_once()
            self.assertFalse(r2["first_run_primed"])
            self.assertTrue(r2["dispatched"])
            self.assertEqual(r2["changed"], {"priors": "222"})

    def test_restart_with_persisted_config_etag_does_not_crash_on_304(self):
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "state.json"
            state_path.write_text(
                json.dumps({"config_etag": '"old-etag"', "sources": {}, "last_dispatch_ts": 0, "last_fingerprint": None}),
                encoding="utf-8",
            )
            w = lw.LineupWatcher(
                repo="Closura/lineup",
                branch="master",
                state_path=state_path,
                token="fake-token",
                dry_run=True,
                node_id="node-a",
            )
            seen_etags = []

            def fake_get(url, *, etag=None, **kwargs):
                seen_etags.append(etag)
                if etag is not None:
                    return 304, None, etag, None
                raw = (REPO_ROOT / "config/sources.yaml").read_bytes()
                return 200, raw, '"new-etag"', None

            with mock.patch.object(lw, "http_get_conditional", side_effect=fake_get):
                cfg = w.refresh_config()
            self.assertIn("tiers", cfg)
            # First call after restart must NOT send If-None-Match when in-memory cache is empty.
            self.assertEqual(seen_etags[0], None)

    def test_candidate_tier_never_triggers_dispatch(self):
        cfg = {
            "watcher": {"poll_interval_seconds": 90, "dispatch_event_type": "x", "cooldown_seconds": 180},
            "tiers": {
                "accepted": {"quantitative": [], "qualitative": []},
                "provisional": {"quantitative": [], "qualitative": []},
                "candidate": {
                    "quantitative": [],
                    "qualitative": [{"id": "reddit", "url": "https://example.com", "kind": "reddit_json", "triggers_dispatch": True}],
                },
            },
        }
        _, _, _, targets = lw.load_watch_sources(cfg)
        self.assertEqual(targets, [])


if __name__ == "__main__":
    unittest.main()
