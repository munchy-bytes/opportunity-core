#!/usr/bin/env python3
"""Source registry, review queue and bounded opt-in monitor. No publishing."""
import argparse
import hashlib
import http.client
import ipaddress
import json
import os
import socket
import ssl
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from validate import ROOT, SC, dt

UTC = timezone.utc
AGENT = "OpenOpportunitiesBot"
METHODS = {"html", "api", "rss"}
REVIEW_DAYS = 90
MAX_BODY = 2 * 1024 * 1024


def stamp(now):
    return now.astimezone(UTC).isoformat().replace("+00:00", "Z")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".source-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, indent=2, ensure_ascii=False, sort_keys=True)
            f.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def endpoint(url):
    """Reject credentials, non-HTTPS, custom ports, fragments and malformed hosts."""
    p = urlsplit(url)
    if (p.scheme != "https" or not p.hostname or p.username is not None
            or p.password is not None or p.port not in (None, 443)
            or p.fragment or any(c.isspace() or ord(c) < 32 for c in url)):
        raise ValueError("unsafe HTTPS endpoint")
    host = p.hostname.encode("idna").decode("ascii").lower().rstrip(".")
    if "." not in host or "\\" in host or host.endswith((".local", ".internal", ".localhost")):
        raise ValueError("non-public hostname")
    # Only reviewed DNS hostnames; no direct IP literals.
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP literal not permitted")
    target = (p.path or "/") + ("?" + p.query if p.query else "")
    if "%" in p.path or "\\" in target or not target.isascii():
        raise ValueError("encoded or non-ASCII paths require manual adapter review")
    return host, target


def signature(s):
    """Changed URL, method or permission review invalidates cached state/holds."""
    keys = ("id", "url", "organization_id", "proposed_method", "access_status",
            "reuse_status", "reviewed_at", "reviewer", "terms_url")
    return hashlib.sha256(json.dumps({k: s[k] for k in keys},
                                    sort_keys=True).encode()).hexdigest()


def validate_registry(sources, organizations):
    validator = Draft202012Validator(SC["source"], format_checker=FormatChecker())
    known = {o["id"] for o in organizations}
    ids, urls = set(), set()
    errors = []
    for s in sources:
        issues = list(validator.iter_errors(s))
        if issues:
            errors.extend("source schema: " + e.message for e in issues)
            continue
        ident = s["id"]
        if ident in ids:
            errors.append("duplicate source ID: " + ident)
        ids.add(ident)
        if s["organization_id"] not in known:
            errors.append("unknown organization: " + ident)
        # Canonicalize host/default port; preserve path and query semantics.
        try:
            key = endpoint(s["url"])
        except (ValueError, UnicodeError):
            # Historical disabled seeds can be retained as manual leads.
            if s["enabled"]:
                errors.append("invalid enabled endpoint: " + ident)
            key = (s["url"], "")
        if key in urls:
            errors.append("duplicate source endpoint: " + ident)
        urls.add(key)
        if s["enabled"] and (s["access_status"] != "allowed"
                             or s["reuse_status"] not in {"link_only", "metadata_allowed"}
                             or not all(s[k] for k in ("reviewed_at", "reviewer", "terms_url"))):
            errors.append("enabled without reviewed permission: " + ident)
    return errors


def gate(s, previous, now):
    if not s["enabled"]:
        return "disabled"
    if s["proposed_method"] not in METHODS:
        return "manual_only"
    if (s["access_status"] != "allowed" or s["reuse_status"] != "metadata_allowed"
            or not all(s[k] for k in ("reviewed_at", "reviewer", "terms_url"))):
        return "permission_review_required"
    try:
        reviewed = dt(s["reviewed_at"])
        endpoint(s["url"])
    except (ValueError, UnicodeError):
        return "permission_review_required"
    if reviewed > now or now - reviewed >= timedelta(days=REVIEW_DAYS):
        return "permission_review_required"
    if previous.get("hold"):
        return "on_hold"
    if previous.get("next_attempt") and dt(previous["next_attempt"]) > now:
        return "not_due"
    if previous.get("last_success") and not previous.get("failures"):
        if dt(previous["last_success"]) + timedelta(days=s["cadence_days"]) > now:
            return "not_due"
    return "due"


def state_for(s, state):
    old = state.get(s["id"], {})
    return old.copy() if old.get("signature") == signature(s) else {"signature": signature(s)}


def plan(sources, state, now, catalog=None):
    return [{"source_id": s["id"], "catalogs": s["catalogs"], "decision": gate(s, state_for(s, state), now)}
            for s in sorted(sources, key=lambda r: r["id"])
            if not catalog or catalog in s["catalogs"]]


class VisibleText(HTMLParser):
    IGNORE = {"script", "style", "noscript", "nav", "header", "footer", "svg", "template"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.parts = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORE:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if self.stack and tag == self.stack[-1]:
            self.stack.pop()

    def handle_data(self, data):
        if not self.stack:
            self.parts.append(data)


def fingerprint(body, method, content_type):
    raw = hashlib.sha256(body).hexdigest()
    # Raw hash is also retained: semantic hashing alone can miss links or markup.
    if method == "html" and "html" in content_type.lower():
        parser = VisibleText()
        parser.feed(body.decode("utf-8", errors="replace"))
        parser.close()
        visible = " ".join(" ".join(parser.parts).split())
        return raw, hashlib.sha256(visible.encode()).hexdigest() if visible else raw
    if method == "api" and "json" in content_type.lower():
        try:
            canonical = json.dumps(json.loads(body), sort_keys=True, separators=(",", ":"))
            return raw, hashlib.sha256(canonical.encode()).hexdigest()
        except (ValueError, UnicodeError):
            pass
    return raw, raw


class MonitorError(Exception):
    def __init__(self, reason, hold=False):
        super().__init__(reason)
        self.reason, self.hold = reason, hold


class PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the exact validated public address, preserving TLS hostname checks."""
    def __init__(self, host, ip, timeout):
        super().__init__(host, port=443, timeout=timeout, context=ssl.create_default_context())
        self.ip = ip

    def connect(self):
        raw = socket.create_connection((self.ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def public_address(host):
    addresses = {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise MonitorError("non_public_dns", hold=True)
    return sorted(addresses, key=lambda a: (":" in a, a))[0]


class HTTPSFetcher:
    """No redirects, proxy, cookies, credentials or private-network access."""
    def __init__(self, request_budget=200, runtime_seconds=900, rate=1):
        self.remaining = request_budget
        self.deadline = time.monotonic() + runtime_seconds
        self.interval = 1 / min(rate, 1)
        self.last = {}
        self.robots = {}
        self.throttled_hosts = set()

    def request(self, host, path, headers=None, limit=MAX_BODY):
        if host in self.throttled_hosts:
            raise MonitorError("host_throttled")
        if self.remaining <= 0 or time.monotonic() >= self.deadline:
            raise MonitorError("run_budget")
        delay = self.interval - (time.monotonic() - self.last.get(host, -1e9))
        if delay > 0:
            if time.monotonic() + delay >= self.deadline:
                raise MonitorError("run_budget")
            time.sleep(delay)
        self.remaining -= 1
        self.last[host] = time.monotonic()
        address = public_address(host)
        timeout = min(15, max(0.1, self.deadline - time.monotonic()))
        conn = PinnedHTTPS(host, address, timeout)
        try:
            conn.request("GET", path, headers={"User-Agent": AGENT, "Accept-Encoding": "identity", **(headers or {})})
            response = conn.getresponse()
            headers = {k.lower(): v for k, v in response.getheaders()}
            if response.status == 429 or (response.status == 503 and headers.get("retry-after")):
                self.throttled_hosts.add(host)
            if response.status == 200:
                if headers.get("content-encoding", "identity").lower() != "identity":
                    raise MonitorError("unsupported_encoding", hold=True)
                body = response.read(limit + 1)
                if len(body) > limit:
                    raise MonitorError("body_limit", hold=True)
            else:
                body = b""
            return response.status, headers, body
        finally:
            conn.close()

    def __call__(self, source, headers):
        host, path = endpoint(source["url"])
        if host not in self.robots:
            code, _, body = self.request(host, "/robots.txt", limit=128 * 1024)
            if code == 404:
                self.robots[host] = None
            elif code == 200:
                lines = body.decode("utf-8-sig", errors="strict").splitlines()
                # Conservative subset: one agent group, plain ASCII prefix rules.
                directives = []
                for line in lines:
                    line = line.split("#", 1)[0].strip()
                    if not line:
                        continue
                    key, sep, value = line.partition(":")
                    if not sep or key.strip().lower() not in {"user-agent", "allow", "disallow", "sitemap"}:
                        raise MonitorError("complex_robots_review", hold=True)
                    directives.append((key.strip().lower(), value.strip()))
                groups = [v for k, v in directives if k == "user-agent"]
                access = [(k, v) for k, v in directives if k in {"allow", "disallow"} and v]
                if (len(groups) > 1 or (access and len(groups) != 1)
                        or any(not v.startswith("/") or not v.isascii()
                               or any(c in v for c in ("*", "$", "%", "\\"))
                               for _, v in access)):
                    raise MonitorError("complex_robots_review", hold=True)
                # Apply even an unrelated single group conservatively. Longest
                # prefix wins; deny on equal length for this stricter pilot.
                self.robots[host] = access
            else:
                raise MonitorError("robots_unavailable", hold=True)
        rules = self.robots[host] or []
        matches = [(len(v), k) for k, v in rules if path.startswith(v)]
        if matches:
            longest = max(n for n, _ in matches)
            if any(k == "disallow" and n == longest for n, k in matches):
                raise MonitorError("robots_disallowed", hold=True)
        return self.request(host, path, headers)


def retry_time(value, now):
    if value:
        try:
            target = now + timedelta(seconds=max(0, int(value)))
        except (ValueError, OverflowError):
            try:
                target = parsedate_to_datetime(value)
                if target.tzinfo is None:
                    target = target.replace(tzinfo=UTC)
            except (ValueError, TypeError, OverflowError):
                target = now
        return max(now + timedelta(minutes=15), target)
    return now + timedelta(minutes=15)


def monitor_one(s, prior, now, fetch, max_attempts=3):
    result = prior.copy()
    result["last_attempt"] = stamp(now)
    headers = {}
    if prior.get("raw_hash"):
        if prior.get("etag"):
            headers["If-None-Match"] = prior["etag"]
        if prior.get("last_modified"):
            headers["If-Modified-Since"] = prior["last_modified"]
    hold, retry = False, None
    try:
        code, response_headers, body = fetch(s, headers)
        if code == 304 and prior.get("raw_hash") and headers:
            status = "not_modified"
        elif code == 200 and body:
            raw, semantic = fingerprint(body, s["proposed_method"], response_headers.get("content-type", ""))
            status = ("first_observation" if not prior.get("raw_hash") else
                      "changed" if semantic != prior.get("semantic_hash") else
                      "raw_changed" if raw != prior.get("raw_hash") else "unchanged")
            result.update(raw_hash=raw, semantic_hash=semantic,
                          etag=response_headers.get("etag"), last_modified=response_headers.get("last-modified"))
        else:
            status = "http_" + str(code)
            hold = code in {401, 403, 404, 410, 451} or 300 <= code < 400 or code in {200, 304}
            if code == 429 or (code == 503 and response_headers.get("retry-after")):
                retry = retry_time(response_headers.get("retry-after"), now)
        result["http_status"] = code
    except MonitorError as exc:
        if exc.reason in {"run_budget", "host_throttled"}:
            return prior, exc.reason
        status, hold = exc.reason, exc.hold
        result["http_status"] = None
    except (OSError, http.client.HTTPException, UnicodeError, ValueError):
        status = "transport_error"
        result["http_status"] = None
    if status in {"first_observation", "changed", "raw_changed", "unchanged", "not_modified"}:
        result.update(last_success=stamp(now), failures=0, hold=False, next_attempt=None)
    else:
        failures = prior.get("failures", 0) + 1
        # Never shorten a server-specified retry deadline.
        retry = max(retry or now, now + timedelta(minutes=min(1440, 15 * 2 ** min(failures - 1, 7))))
        result.update(failures=failures, hold=hold or failures >= max_attempts, next_attempt=stamp(retry))
    result["status"] = status
    return result, status


def run_monitor(sources, state, policy, now, fetch, catalog=None, live=False, limit=None):
    decisions = plan(sources, state, now, catalog)
    out = state.copy()
    events = []
    if live and policy.get("automation_enabled") is not True:
        raise ValueError("live collection disabled in policy")
    remaining = min(limit or policy["max_fetches_per_catalog_run"], policy["max_fetches_per_catalog_run"])
    lookup = {s["id"]: s for s in sources}
    for item in decisions:
        if not live or item["decision"] != "due" or remaining <= 0:
            continue
        s = lookup[item["source_id"]]
        prior = state_for(s, state)
        result, status = monitor_one(s, prior, now, fetch, policy["max_attempts"])
        if status == "run_budget":
            break
        if status == "host_throttled":
            events.append({"source_id": s["id"], "status": status, "observed_at": stamp(now),
                           "requires_reverification": False, "hold": False})
            continue
        remaining -= 1
        out[s["id"]] = result
        events.append({"source_id": s["id"], "status": status, "observed_at": stamp(now),
                       "requires_reverification": status not in {"unchanged", "not_modified"},
                       "hold": result["hold"]})
    report = {"as_of": stamp(now), "live": live, "catalog": catalog,
              "decisions": dict(Counter(p["decision"] for p in decisions)),
              "plan": decisions, "events": events}
    return out, report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["plan", "monitor", "review-queue"])
    ap.add_argument("--catalog", choices=["writing", "certification", "scholarship", "phd"])
    ap.add_argument("--state", type=Path, default=ROOT / ".local/source-state.json")
    ap.add_argument("--report", type=Path)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--live", action="store_true", help="also requires policy enablement and source approval")
    args = ap.parse_args()
    if args.live and args.command != "monitor":
        ap.error("--live is only valid with monitor")
    if args.limit is not None and args.limit <= 0:
        ap.error("--limit must be positive")
    # Telemetry must never overwrite repository input files.
    local = (ROOT / ".local").resolve()
    for path in (args.state, args.report):
        if path is not None and not path.resolve().is_relative_to(local):
            ap.error("state and reports must be under .local/")
    sources = read_json(ROOT / "data/sources.json")
    errors = validate_registry(sources, read_json(ROOT / "data/organizations.json"))
    if errors:
        ap.error("; ".join(errors))
    policy = read_json(ROOT / "config/policy.json")
    now = datetime.now(UTC)
    state = read_json(args.state) if args.state.exists() else {}
    if args.command == "review-queue":
        report = {"as_of": stamp(now), "sources": [
            {"source_id": s["id"], "url": s["url"], "access": s["access_status"],
             "reuse": s["reuse_status"], "decision": gate(s, state_for(s, state), now)}
            for s in sources if (not args.catalog or args.catalog in s["catalogs"])
            and gate(s, state_for(s, state), now) not in {"due", "not_due"}]}
    else:
        if args.live and policy.get("automation_enabled") is not True:
            ap.error("live collection disabled in policy")
        fetcher = HTTPSFetcher(policy["max_fetches_per_catalog_run"], policy["max_runtime_minutes"] * 60,
                               policy["max_requests_per_host_per_second"]) if args.live else None
        updated, report = run_monitor(sources, state, policy, now, fetcher, args.catalog, args.live, args.limit)
        if args.live:
            atomic_json(args.state, updated)
    if args.report:
        atomic_json(args.report, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
