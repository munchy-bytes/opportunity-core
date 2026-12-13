"""Network-free tests of source monitoring and approval rules."""
import copy
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from source_manager import (ROOT, MonitorError, atomic_json, dt, endpoint, fingerprint,
    gate, monitor_one, plan, public_address, read_json, run_monitor, signature,
    state_for, validate_registry, HTTPSFetcher)

NOW = dt("2026-12-14T12:00:00Z")
SEEDS = read_json(ROOT / "data/sources.json")
POLICY = read_json(ROOT / "config/policy.json")


def approved():
    s = copy.deepcopy(SEEDS[0])
    s.update(url="https://example.org/program", enabled=True, proposed_method="html",
             access_status="allowed", reuse_status="metadata_allowed",
             reviewed_at="2026-12-14T00:00:00Z", reviewer="test",
             terms_url="https://example.org/terms")
    return s


def response(body=b"<main>Open</main>", status=200, **headers):
    return lambda s, h: (status, {"content-type": "text/html", **headers}, body)


class SourceTests(unittest.TestCase):
    def test_seed_registry(self):
        self.assertTrue(SEEDS)
        self.assertFalse(validate_registry(SEEDS, read_json(ROOT / "data/organizations.json")))
        disabled = {**approved(), "enabled": False}
        self.assertEqual(plan([disabled], {}, NOW)[0]["decision"], "disabled")

    def test_duplicate(self):
        self.assertTrue(validate_registry([SEEDS[0], SEEDS[0]], read_json(ROOT / "data/organizations.json")))

    def test_dry_run_never_fetches(self):
        def fail(*args):
            self.fail("dry run must not fetch")
        state, report = run_monitor([approved()], {}, POLICY, NOW, fail)
        self.assertEqual(state, {})
        self.assertEqual(report["events"], [])

    def test_global_switch(self):
        with self.assertRaises(ValueError):
            run_monitor([approved()], {}, POLICY, NOW, None, live=True)

    def test_unapproved_and_link_only_blocked(self):
        s = approved()
        for changes in ({"access_status": "unknown"}, {"reuse_status": "link_only"}, {"terms_url": None}):
            self.assertEqual(gate({**s, **changes}, {}, NOW), "permission_review_required")

    def test_manual_only(self):
        self.assertEqual(gate({**approved(), "proposed_method": "manual"}, {}, NOW), "manual_only")

    def test_review_expires(self):
        self.assertEqual(gate(approved(), {}, NOW + timedelta(days=91)), "permission_review_required")

    def test_endpoint(self):
        for url in ["http://example.org", "https://127.0.0.1/", "https://a.internal/",
                    "https://user@example.org/", "https://example.org:8443/", "https://example.org/#foo"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                endpoint(url)
        self.assertEqual(endpoint("https://example.org/a?q=1"), ("example.org", "/a?q=1"))

    def test_private_dns_blocked(self):
        with patch("source_manager.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaises(MonitorError):
                public_address("example.org")

    def test_first_and_changed(self):
        s = approved()
        first, status = monitor_one(s, state_for(s, {}), NOW, response(etag='"v1"'))
        self.assertEqual(status, "first_observation")
        new, status = monitor_one(s, first, NOW, response(b"<main>Closed</main>"))
        self.assertEqual(status, "changed")
        self.assertNotEqual(first["semantic_hash"], new["semantic_hash"])

    def test_noise_and_link_change(self):
        s = approved()
        a, _ = monitor_one(s, state_for(s, {}), NOW, response(b"<nav>A</nav><main>Open</main>"))
        b, status = monitor_one(s, a, NOW, response(b"<nav>B</nav><main>Open</main>"))
        self.assertEqual(status, "raw_changed")
        self.assertEqual(a["semantic_hash"], b["semantic_hash"])
        self.assertNotEqual(a["raw_hash"], b["raw_hash"])

    def test_conditional_304(self):
        s = approved()
        a, _ = monitor_one(s, state_for(s, {}), NOW, response(etag='"v1"'))
        def fetch(source, headers):
            self.assertEqual(headers["If-None-Match"], '"v1"')
            return 304, {}, b""
        b, status = monitor_one(s, a, NOW + timedelta(days=1), fetch)
        self.assertEqual(status, "not_modified")
        self.assertEqual(a["raw_hash"], b["raw_hash"])

    def test_failure_preserves_last_success(self):
        s = approved()
        a, _ = monitor_one(s, state_for(s, {}), NOW, response())
        b, status = monitor_one(s, a, NOW + timedelta(days=1), response(status=403))
        self.assertEqual(status, "http_403")
        self.assertTrue(b["hold"])
        self.assertEqual(a["last_success"], b["last_success"])
        self.assertEqual(a["raw_hash"], b["raw_hash"])

    def test_429_retry_after(self):
        s = approved()
        a, _ = monitor_one(s, state_for(s, {}), NOW, response(status=429, **{"retry-after": "7200"}))
        self.assertEqual(dt(a["next_attempt"]), NOW + timedelta(hours=2))
        self.assertEqual(gate(s, a, NOW + timedelta(minutes=30)), "not_due")

    def test_retry_limit(self):
        s = approved()
        state = state_for(s, {})
        for n in range(3):
            state, _ = monitor_one(s, state, NOW + timedelta(hours=n), response(status=503))
        self.assertTrue(state["hold"])
        self.assertEqual(gate(s, state, NOW + timedelta(days=1)), "on_hold")

    def test_cadence_and_review_reset(self):
        s = approved()
        a, _ = monitor_one(s, state_for(s, {}), NOW, response())
        self.assertEqual(gate(s, a, NOW), "not_due")
        self.assertEqual(gate(s, a, NOW + timedelta(days=7)), "due")
        self.assertEqual(state_for({**s, "url": "https://example.org/new"}, {s["id"]: a}),
                         {"signature": signature({**s, "url": "https://example.org/new"})})

    def test_live_budget_and_catalog(self):
        s = approved()
        b = {**s, "id": "src-other", "url": "https://example.org/other"}
        policy = {**POLICY, "automation_enabled": True}
        state, report = run_monitor([s, b], {}, policy, NOW, response(), "writing", True, 1)
        self.assertEqual(len(state), 1)
        self.assertEqual(len(report["events"]), 1)
        self.assertTrue(report["events"][0]["requires_reverification"])

    def test_robots_block(self):
        fetcher = HTTPSFetcher()
        with patch.object(fetcher, "request", return_value=(200, {}, b"User-agent: *\nDisallow: /")) as req:
            with self.assertRaises(MonitorError):
                fetcher(approved(), {})
            self.assertEqual(req.call_count, 1)

    def test_robots_complex_hold(self):
        fetcher = HTTPSFetcher()
        with patch.object(fetcher, "request", return_value=(200, {}, b"User-agent: *\nDisallow: /*private")):
            with self.assertRaises(MonitorError):
                fetcher(approved(), {})

    def test_robots_longest_prefix(self):
        fetcher = HTTPSFetcher()
        with patch.object(fetcher, "request", return_value=(200, {}, b"User-agent: *\nAllow: /\nDisallow: /program")) as req:
            with self.assertRaises(MonitorError):
                fetcher(approved(), {})
            self.assertEqual(req.call_count, 1)

    def test_robots_invalid_body(self):
        fetcher = HTTPSFetcher()
        with patch.object(fetcher, "request", return_value=(200, {}, b"<html>Access denied</html>")):
            with self.assertRaises(MonitorError):
                fetcher(approved(), {})

    def test_host_throttle(self):
        fetcher = HTTPSFetcher()
        fetcher.throttled_hosts.add("example.org")
        with patch("source_manager.public_address") as resolve:
            with self.assertRaises(MonitorError):
                fetcher.request("example.org", "/")
            resolve.assert_not_called()

    def test_redirect_hold(self):
        s = approved()
        a, _ = monitor_one(s, state_for(s, {}), NOW, response(status=302))
        self.assertTrue(a["hold"])

    def test_atomic_state(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "state.json"
            atomic_json(p, {"test": True})
            self.assertEqual(read_json(p), {"test": True})


if __name__ == "__main__":
    unittest.main()
