"""Offline test fixtures for deterministic intake and fail-closed readiness."""
import copy
import unittest

from candidate_pipeline import build, digest, normalize, validate_bundle, writer_leads, url_key
from review_gate import assess, source_snapshot
from source_manager import read_json
from validate import ROOT, dt

NOW = dt("2026-12-14T12:00:00Z")
STAMP = "2026-12-14T00:00:00Z"
SOURCES = read_json(ROOT / "data/sources.json")
ORGS = read_json(ROOT / "data/organizations.json")
POLICY = read_json(ROOT / "config/policy.json")


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.leads = writer_leads(SOURCES, ORGS, STAMP)
        self.bundle = build(self.leads, SOURCES, ORGS)

    def test_seed_leads(self):
        self.assertEqual(len(self.leads), sum("writing" in s["catalogs"] and s["kind"] != "repository" for s in SOURCES))
        self.assertTrue(self.leads)
        self.assertFalse(validate_bundle(self.bundle, SOURCES, ORGS, NOW))
        for o in self.bundle["opportunities"]:
            self.assertEqual(o["lifecycle"], "unknown")
            self.assertEqual(o["details"]["compensation_status"], "unconfirmed")
            self.assertIsNone(o["details"]["compensation"]["min"])
            self.assertFalse(o["evidence"])

    def test_repeatable(self):
        self.assertEqual(self.bundle, build(list(reversed(self.leads)), SOURCES, ORGS))

    def test_exact_duplicate(self):
        b = build([self.leads[0], self.leads[0]], SOURCES, ORGS)
        self.assertEqual(b["exact_duplicates"], 1)
        self.assertEqual(len(b["opportunities"]), 1)

    def test_conflict_quarantined(self):
        a = copy.deepcopy(self.leads[0])
        a["opportunity"]["summary"] = "Different claim"
        b = build([self.leads[0], a], SOURCES, ORGS)
        self.assertEqual(len(b["conflicts"]), 1)
        self.assertFalse(b["opportunities"])

    def test_cycle_identity(self):
        a = copy.deepcopy(self.leads[0])
        a["cycle_key"] = "2027-intake"
        b = build([self.leads[0], a], SOURCES, ORGS)
        self.assertEqual(len(b["programs"]), 1)
        self.assertEqual(len(b["opportunities"]), 2)

    def test_refuse_published_intake(self):
        a = copy.deepcopy(self.leads[0])
        a["opportunity"]["publication"]["status"] = "published"
        with self.assertRaises(ValueError):
            build([a], SOURCES, ORGS)

    def test_refuse_verified_intake(self):
        a = copy.deepcopy(self.leads[0])
        a["opportunity"]["verification"]["last_verified"] = STAMP
        with self.assertRaises(ValueError):
            build([a], SOURCES, ORGS)

    def test_unknown_source(self):
        a = copy.deepcopy(self.leads[0])
        a["opportunity"]["evidence"] = [{"source_id": "src-missing"}]
        with self.assertRaises(ValueError):
            build([a], SOURCES, ORGS)

    def test_url_identity(self):
        self.assertEqual(url_key("https://EXAMPLE.org:443/a?q=1"), "https://example.org/a?q=1")
        self.assertNotEqual(url_key("https://example.org/a"), url_key("https://example.org/a/"))

    def test_leads_all_blocked(self):
        result = assess(self.bundle, [], SOURCES, ORGS, NOW, POLICY)
        self.assertEqual(result["ready_count"], 0)
        self.assertEqual(result["blocked_count"], len(self.leads))

    def observation(self):
        # Synthetic data representing a hypothetical approved provider observation.
        s = copy.deepcopy(SOURCES[1])
        s.update(role="primary", access_status="allowed", reuse_status="metadata_allowed",
                 reviewed_at=STAMP, reviewer="rights-reviewer", terms_url="https://example.org/terms")
        a = copy.deepcopy(next(x for x in self.leads if x["program"]["external_id"] == s["id"]))
        a["origin"], a["extracted_by"] = "provider_observation", "extractor"
        o = a["opportunity"]
        o["lifecycle"] = "rolling"
        o["eligibility"]["geography"] = "global"
        o["application"]["apply_url"] = s["url"]
        o["application"]["deadline"]["kind"] = "rolling"
        o["details"]["compensation_status"] = "confirmed_paid"
        o["details"]["compensation"].update(unit="article", basis="unknown")
        o["evidence"] = [{"source_id": s["id"], "url": s["url"], "locator": "Synthetic test section",
                          "observed_at": STAMP, "paths": ["/title", "/organization_id", "/application/apply_url",
                          "/application/deadline", "/lifecycle", "/eligibility", "/details/subtype",
                          "/details/compensation_status", "/details/compensation"],
                          "observation": "Synthetic fixture only", "relation": "supports"}]
        sources = [s if x["id"] == s["id"] else x for x in SOURCES]
        b = build([a], sources, ORGS)
        record = b["opportunities"][0]
        r = {"opportunity_id": record["id"], "decision": "approve", "reviewer": "independent-reviewer",
             "reviewed_at": STAMP, "candidate_hash": digest(record), "source_hashes": {s["id"]: source_snapshot(s)}}
        return b, sources, r

    def test_ready_simulation(self):
        b, sources, r = self.observation()
        result = assess(b, [r], sources, ORGS, NOW, POLICY)
        self.assertEqual(result["ready_count"], 1, result)
        self.assertFalse(result["publication_enabled"])
        self.assertEqual(b["opportunities"][0]["publication"]["status"], "candidate")

    def test_same_reviewer_blocked(self):
        b, sources, r = self.observation()
        r["reviewer"] = "extractor"
        self.assertEqual(assess(b, [r], sources, ORGS, NOW, POLICY)["ready_count"], 0)

    def test_candidate_edit_invalidates_review(self):
        b, sources, r = self.observation()
        b["opportunities"][0]["summary"] = "Edited"
        self.assertEqual(assess(b, [r], sources, ORGS, NOW, POLICY)["ready_count"], 0)

    def test_source_edit_invalidates_review(self):
        b, sources, r = self.observation()
        sources[1]["notes"] = "Changed terms"
        self.assertEqual(assess(b, [r], sources, ORGS, NOW, POLICY)["ready_count"], 0)

    def test_discovery_origin_blocks_approval(self):
        b, sources, r = self.observation()
        b["intake"][0]["origin"] = "registry_lead"
        self.assertEqual(assess(b, [r], sources, ORGS, NOW, POLICY)["ready_count"], 0)

    def test_missing_evidence_path(self):
        b, sources, r = self.observation()
        o = b["opportunities"][0]
        o["evidence"][0]["paths"].remove("/eligibility")
        r["candidate_hash"] = b["intake"][0]["candidate_hash"] = digest(o)
        self.assertEqual(assess(b, [r], sources, ORGS, NOW, POLICY)["ready_count"], 0)


if __name__ == "__main__":
    unittest.main()
