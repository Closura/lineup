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

    def test_transient_dispatch_error_does_not_swallow_change_on_retry(self):
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "state.json"
            w = lw.LineupWatcher(
                repo="Closura/lineup",
                branch="master",
                state_path=state_path,
                token="fake-token",
                local_sources_path=REPO_ROOT / "config/sources.yaml",
                dry_run=False,
                node_id="node-a",
            )
            r1_map = {
                "commits/data-live": (200, b'{"sha":"111"}', "e1", None),
                "openrouter.ai": (200, b'{"data":[{"id":"m1"}]}', "e2", None),
                "youtube.com": (200, b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><entry><yt:videoId>v1</yt:videoId></entry></feed>', "e3", None),
            }
            r2_map = dict(r1_map, **{"commits/data-live": (200, b'{"sha":"222"}', "e1b", None)})

            def mk_get(m):
                return lambda url, **kw: next(v for k, v in m.items() if k in url)

            with mock.patch.object(lw, "http_get_conditional", side_effect=mk_get(r1_map)):
                w.poll_once()

            # Poll 2: transient 502 on dispatch -> must NOT advance src_state in memory.
            with mock.patch.object(lw, "http_get_conditional", side_effect=mk_get(r2_map)), mock.patch.object(
                lw, "send_workflow_dispatch", side_effect=RuntimeError("502 Bad Gateway")
            ):
                with self.assertRaises(RuntimeError):
                    w.poll_once()

            # Poll 3: retry succeeds and dispatches the change.
            with mock.patch.object(lw, "http_get_conditional", side_effect=mk_get(r2_map)), mock.patch.object(
                lw, "send_workflow_dispatch", return_value=204
            ) as mock_disp:
                r3 = w.poll_once()
            self.assertTrue(r3["dispatched"])
            self.assertEqual(mock_disp.call_count, 1)

    def test_ensure_promotion_pr_creates_updates_and_dedups_concurrent_ha_race(self):
        # 1. In sync -> no-op
        with mock.patch.object(lw, "_github_api_json", return_value={"ahead_by": 0}):
            sha, pr, act = lw.ensure_promotion_pr("Closura/lineup", "master", "accepted", "tok")
        self.assertEqual((sha, pr, act), (None, None, "in_sync"))

        # 2. Ahead -> creates PR when none open
        calls = []

        def fake_api_create(url, token, *, method="GET", payload=None, timeout=20.0):
            calls.append((method, url))
            if "/compare/" in url:
                return {"ahead_by": 2, "commits": [{"sha": "aaaa1111bbbb2222"}]}
            if method == "GET" and "/pulls?" in url:
                return []
            if method == "POST" and url.endswith("/pulls"):
                return {"number": 7}
            raise AssertionError((method, url))

        with mock.patch.object(lw, "_github_api_json", side_effect=fake_api_create), mock.patch.object(
            lw, "http_get_conditional", return_value=(200, b'{"snapshot_date":"2026-12-24"}', None, None)
        ):
            sha, pr, act = lw.ensure_promotion_pr("Closura/lineup", "master", "accepted", "tok")
        self.assertEqual((sha, pr, act), ("aaaa1111bbbb2222", 7, "created"))

        # 3. Same head SHA -> skips immediately
        with mock.patch.object(lw, "_github_api_json", return_value={"ahead_by": 2, "commits": [{"sha": "aaaa1111bbbb2222"}]}):
            sha, pr, act = lw.ensure_promotion_pr("Closura/lineup", "master", "accepted", "tok", last_pr_head_sha="aaaa1111bbbb2222")
        self.assertEqual((sha, pr, act), ("aaaa1111bbbb2222", None, "unchanged"))

        # 4. Open PR exists with new head SHA -> updates PR
        def fake_api_update(url, token, *, method="GET", payload=None, timeout=20.0):
            if "/compare/" in url:
                return {"ahead_by": 3, "commits": [{"sha": "cccc3333dddd4444"}]}
            if method == "GET" and "/pulls?" in url:
                return [{"number": 7}]
            if method == "PATCH" and url.endswith("/pulls/7"):
                return {"number": 7}
            raise AssertionError((method, url))

        with mock.patch.object(lw, "_github_api_json", side_effect=fake_api_update), mock.patch.object(
            lw, "http_get_conditional", return_value=(200, b'{"snapshot_date":"2026-12-25"}', None, None)
        ):
            sha, pr, act = lw.ensure_promotion_pr("Closura/lineup", "master", "accepted", "tok", last_pr_head_sha="aaaa1111bbbb2222")
        self.assertEqual((sha, pr, act), ("cccc3333dddd4444", 7, "updated"))


if __name__ == "__main__":
    unittest.main()
