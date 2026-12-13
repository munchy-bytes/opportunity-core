#!/usr/bin/env python3
"""Offline pilot review readiness gate. Produces decisions, never publishes."""
import argparse
import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path

from candidate_pipeline import canonical, digest, validate_bundle
from source_manager import read_json, atomic_json, stamp
from validate import ROOT, dt

UTC = timezone.utc


def source_snapshot(source):
    return digest(source)


def assess(bundle, reviews, sources, organizations, now, policy):
    """Explicit review of exact record and source snapshots is required.

    Reviewer strings are assertions, not authentication. A maintainer must approve
    the resulting publication PR separately, and inspect the actual source evidence.
    """
    by_source = {s["id"]: s for s in sources}
    intake = {r["opportunity_id"]: r for r in bundle["intake"]}
    by_review = {}
    for review in reviews:
        by_review.setdefault(review.get("opportunity_id"), []).append(review)
    results = []
    ready = []
    for candidate in bundle["opportunities"]:
        oid = candidate["id"]
        meta = intake.get(oid, {})
        reasons = []
        if candidate["publication"]["status"] != "candidate":
            reasons.append("not_a_candidate")
        if meta.get("origin") != "provider_observation":
            reasons.append("discovery_or_synthetic_only")
        if meta.get("candidate_hash") != digest(candidate):
            reasons.append("candidate_snapshot_mismatch")
        rs = by_review.get(oid, [])
        review = rs[0] if len(rs) == 1 else {}
        if not review or review.get("decision") != "approve":
            reasons.append("independent_approval_missing_or_ambiguous")
        actor = review.get("reviewer")
        if not isinstance(actor, str) or not actor.strip() or not meta.get("extracted_by") or actor.strip().casefold() == meta["extracted_by"].strip().casefold():
            reasons.append("distinct_reviewer_required")
        if review.get("candidate_hash") != digest(candidate):
            reasons.append("reviewed_candidate_changed")
        try:
            reviewed = dt(review["reviewed_at"])
            if reviewed > now or now - reviewed > timedelta(days=7):
                reasons.append("review_timestamp_outside_window")
        except (KeyError, TypeError, ValueError):
            reviewed = None
            reasons.append("invalid_review_timestamp")
        snapshots = review.get("source_hashes", {})
        if not isinstance(snapshots, dict):
            snapshots = {}
        if not candidate["evidence"]:
            reasons.append("no_evidence")
        for e in candidate["evidence"]:
            s = by_source.get(e["source_id"])
            if e["relation"] == "contradicts":
                reasons.append("contradictory_evidence_requires_resolution")
            if not s or snapshots.get(e["source_id"]) != source_snapshot(s):
                reasons.append("source_snapshot_missing_or_changed")
                continue
            if (s["role"] != "primary" or s["organization_id"] != candidate["organization_id"]
                    or candidate["type"] not in s["catalogs"] or e["url"] != s["url"]
                    or s["access_status"] != "allowed" or s["reuse_status"] != "metadata_allowed"
                    or not s["reviewer"] or not s["terms_url"] or not s["reviewed_at"]):
                reasons.append("unapproved_or_nonprimary_evidence")
            else:
                observed, permission_date = dt(e["observed_at"]), dt(s["reviewed_at"])
                if permission_date > observed or now - permission_date >= timedelta(days=90):
                    reasons.append("source_review_stale_or_after_observation")
                if reviewed is None or observed > reviewed:
                    reasons.append("evidence_after_review")
        if not reasons:
            proposed = copy.deepcopy(candidate)
            proposed["verification"] = {"status": "human_reviewed", "last_attempt": stamp(reviewed),
                                        "last_verified": stamp(reviewed), "reviewer": actor.strip()}
            proposed["publication"] = {"status": "published", "reason": "Independent review readiness check", "archived_on": None}
            # Only simulate promotion in a temporary dataset; no published record is exported.
            errors = validate_bundle({"programs": bundle["programs"], "opportunities": [proposed]},
                                     sources, organizations, now)
            if errors:
                reasons.extend(errors)
        if not reasons:
            ready.append(oid)
        results.append({"opportunity_id": oid, "decision": "ready_for_maintainer_pr" if not reasons else "blocked",
                        "reasons": sorted(set(reasons))})
    # Verify the proposed ready set together to catch cross-record policy conflicts.
    if ready:
        promoted = []
        for o in bundle["opportunities"]:
            if o["id"] in ready:
                r = by_review[o["id"]][0]
                p = copy.deepcopy(o)
                p["verification"] = {"status": "human_reviewed", "last_attempt": r["reviewed_at"],
                                     "last_verified": r["reviewed_at"], "reviewer": r["reviewer"]}
                p["publication"] = {"status": "published", "reason": "Readiness simulation", "archived_on": None}
                promoted.append(p)
        errors = validate_bundle({"programs": bundle["programs"], "opportunities": promoted}, sources, organizations, now)
        if errors:
            for row in results:
                if row["opportunity_id"] in ready:
                    row.update(decision="blocked", reasons=["batch_policy_conflict"] + errors)
            ready = []
    return {"as_of": stamp(now), "publication_enabled": False, "requires_maintainer_pr": True,
            "ready_count": len(ready), "blocked_count": len(results) - len(ready), "decisions": results}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bundle", required=True, type=Path)
    ap.add_argument("--reviews", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--as-of")
    args = ap.parse_args()
    if not args.output.resolve().is_relative_to((ROOT / ".local").resolve()):
        ap.error("output must be under .local/")
    sources, orgs = (read_json(ROOT / "data" / (x + ".json")) for x in ("sources", "organizations"))
    bundle = read_json(args.bundle)
    now = dt(args.as_of) if args.as_of else datetime.now(UTC)
    errors = validate_bundle(bundle, sources, orgs, now)
    if errors:
        ap.error("; ".join(errors))
    report = assess(bundle, read_json(args.reviews) if args.reviews else [], sources, orgs, now,
                    read_json(ROOT / "config/policy.json"))
    atomic_json(args.output, report)
    print(canonical({k: v for k, v in report.items() if k != "decisions"}))


if __name__ == "__main__":
    main()
