#!/usr/bin/env python3
"""Offline, deterministic candidate intake. Never publishes or contacts providers."""
import argparse
import copy
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, urlunsplit

from source_manager import atomic_json, read_json, stamp
from validate import ROOT, SC, REG, validate
from jsonschema import Draft202012Validator, FormatChecker

UTC = timezone.utc
CATALOGS = {"certification", "writing", "scholarship", "phd"}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def text(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def url_key(value):
    """Conservative identity: preserve path, query and fragment semantics."""
    p = urlsplit(value)
    if (p.scheme.lower() != "https" or not p.hostname or p.username is not None
            or p.password is not None or p.port not in (None, 443)
            or any(c.isspace() for c in value)):
        raise ValueError("expected public HTTPS URL")
    host = p.hostname.encode("idna").decode("ascii").lower()
    return urlunsplit(("https", host, p.path or "/", p.query, p.fragment))


def schema_check(name, record):
    Draft202012Validator(SC[name], registry=REG, format_checker=FormatChecker()).validate(record)


def program_key(record):
    # Prefer a stable provider-specific identity; never merge solely by title.
    identity = record["external_id"] or url_key(record["canonical_url"])
    return [record["organization_id"], record["type"], identity]


def program_id(record):
    return "prog-" + record["type"] + "-" + digest(program_key(record))[:24]


def opportunity_id(program, cycle_key):
    # Cycle key must be explicit and stable: do not derive it from changing deadlines.
    if not isinstance(cycle_key, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}", cycle_key):
        raise ValueError("explicit stable cycle_key required")
    return "opp-" + program["type"] + "-" + digest([program["id"], cycle_key])[:24]


def normalize(envelope, source_ids, org_ids):
    """Accept a structured extraction envelope; retain uncertainty and evidence."""
    if set(envelope) != {"program", "opportunity", "cycle_key", "extracted_by", "origin"}:
        raise ValueError("invalid extraction envelope fields")
    actor = envelope["extracted_by"]
    if not isinstance(actor, str) or not actor.strip():
        raise ValueError("extractor identity required")
    if envelope["origin"] not in {"registry_lead", "provider_observation", "synthetic"}:
        raise ValueError("invalid origin")
    p, o = copy.deepcopy(envelope["program"]), copy.deepcopy(envelope["opportunity"])
    if o["publication"]["status"] != "candidate" or o["verification"]["status"] not in {"unverified", "needs_review"}:
        raise ValueError("intake accepts unverified candidates only")
    if o["verification"]["last_verified"] or o["verification"]["reviewer"]:
        raise ValueError("intake cannot assign verification")
    if p["organization_id"] not in org_ids or p["organization_id"] != o["organization_id"] or p["type"] != o["type"]:
        raise ValueError("inconsistent organization/type")
    if p["type"] not in CATALOGS:
        raise ValueError("unknown catalog")
    p["title"] = text(p["title"])
    p["canonical_url"] = url_key(p["canonical_url"])
    p["id"] = program_id(p)
    o["id"] = opportunity_id(p, envelope["cycle_key"])
    o["program_id"] = p["id"]
    for k in ("title", "summary"):
        o[k] = text(o[k])
    for k in ("disciplines", "audience", "languages"):
        o[k] = sorted(set(o[k]))
    for e in o["evidence"]:
        if e["source_id"] not in source_ids:
            raise ValueError("unknown evidence source")
        e["paths"] = sorted(set(e["paths"]))
    o["evidence"] = sorted(o["evidence"], key=canonical)
    schema_check("program", p)
    schema_check("opportunity", o)
    return {"program": p, "opportunity": o, "cycle_key": envelope["cycle_key"],
            "extracted_by": actor.strip(), "origin": envelope["origin"]}


def build(envelopes, sources, organizations):
    source_ids = {s["id"] for s in sources}
    org_ids = {o["id"] for o in organizations}
    programs, records, conflicts, exact = {}, {}, [], 0
    blocked = set()
    for raw in envelopes:
        e = normalize(raw, source_ids, org_ids)
        p, o = e["program"], e["opportunity"]
        pid, oid = p["id"], o["id"]
        if pid in programs and programs[pid] != p:
            conflicts.append({"kind": "program_collision", "program_id": pid})
            blocked.add(pid)
        else:
            programs[pid] = p
        if oid in records:
            if records[oid] == e:
                exact += 1
            else:
                conflicts.append({"kind": "candidate_collision", "opportunity_id": oid})
                blocked.add(oid)
        else:
            records[oid] = e
    # Do not silently choose between conflicting records.
    selected = [e for k, e in sorted(records.items())
                if k not in blocked and e["program"]["id"] not in blocked]
    used = {e["program"]["id"] for e in selected}
    return {"programs": [p for k, p in sorted(programs.items()) if k in used],
            "opportunities": [e["opportunity"] for e in selected],
            "intake": [{"opportunity_id": e["opportunity"]["id"], "cycle_key": e["cycle_key"],
                        "origin": e["origin"], "extracted_by": e["extracted_by"],
                        "candidate_hash": digest(e["opportunity"])} for e in selected],
            "conflicts": conflicts, "exact_duplicates": exact}


def validate_bundle(bundle, sources, organizations, now):
    with TemporaryDirectory() as folder:
        path = Path(folder)
        for name, rows in (("programs", bundle["programs"]), ("opportunities", bundle["opportunities"]),
                           ("sources", sources), ("organizations", organizations)):
            atomic_json(path / (name + ".json"), rows)
        return validate(path, now)


def writer_leads(sources, organizations, observed_at):
    """Convert registry endpoints to discovery-only leads, not provider claims."""
    names = {o["id"]: o["name"] for o in organizations}
    envelopes = []
    for s in sorted(sources, key=lambda r: r["id"]):
        if "writing" not in s["catalogs"] or s["kind"] == "repository":
            continue
        title = names[s["organization_id"]] + " — contributor program lead"
        p = {"id": "placeholder", "organization_id": s["organization_id"], "type": "writing",
             "title": title, "canonical_url": s["url"], "external_id": s["id"]}
        o = {"schema_version": "0.1.0", "id": "placeholder", "program_id": "placeholder",
             "organization_id": s["organization_id"], "type": "writing", "title": title,
             "summary": "Registry discovery lead only. Current acceptance, cash compensation and eligibility are unverified.",
             "translations": {}, "disciplines": [], "audience": [],
             "eligibility": {"geography": "unknown", "countries": [], "residency": None,
                             "education_levels": [], "restrictions": None},
             "location": {"countries": [], "city": None, "mode": "unknown"}, "languages": [],
             "application": {"official_url": s["url"], "apply_url": None, "instructions": None,
                             "opens_on": None, "deadline": {"kind": "unknown", "date": None,
                             "timestamp": None, "timezone": None}, "starts_on": None},
             "lifecycle": "unknown",
             "verification": {"status": "unverified", "last_attempt": None, "last_verified": None, "reviewer": None},
             "publication": {"status": "candidate", "reason": "Discovery lead; provider review required", "archived_on": None},
             "evidence": [], "discovered_at": observed_at, "updated_at": observed_at,
             "details": {"subtype": "contributor_program", "compensation_status": "unconfirmed",
                         "compensation": {"min": None, "max": None, "currency": None, "unit": "unknown", "basis": "unknown"},
                         "payment_conditions": None, "content_types": [], "expertise": None,
                         "ai_policy": None, "rights_policy": None, "word_count": None}}
        envelopes.append({"program": p, "opportunity": o, "cycle_key": "initial-lead",
                          "extracted_by": "registry-seed-adapter", "origin": "registry_lead"})
    return envelopes


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["writer-leads", "intake"])
    ap.add_argument("--input", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--as-of", help="RFC3339 time for reproducible snapshots")
    args = ap.parse_args()
    if not args.output.resolve().is_relative_to((ROOT / ".local").resolve()):
        ap.error("output must be under .local/")
    from validate import dt
    now = dt(args.as_of) if args.as_of else datetime.now(UTC)
    sources, orgs = (read_json(ROOT / "data" / (x + ".json")) for x in ("sources", "organizations"))
    if args.command == "intake" and args.input is None:
        ap.error("--input required")
    envelopes = writer_leads(sources, orgs, stamp(now)) if args.command == "writer-leads" else read_json(args.input)
    bundle = build(envelopes, sources, orgs)
    errors = validate_bundle(bundle, sources, orgs, now)
    if errors:
        ap.error("; ".join(errors))
    atomic_json(args.output, bundle)
    print(canonical({"candidates": len(bundle["opportunities"]), "conflicts": len(bundle["conflicts"]),
                     "exact_duplicates": bundle["exact_duplicates"], "publication": "disabled"}))


if __name__ == "__main__":
    main()
