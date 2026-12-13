# 09 · Source Management Engine

Implementation of roadmap issue #3, first pilot iteration. The canonical seed registry remains unchanged: all 136 endpoints are disabled. No live network collection is scheduled or enabled. No opportunities are created, modified, archived or published by this engine.

## Commands

From the repository root, install requirements and run:

    python tools/source_manager.py plan
    python tools/source_manager.py review-queue --catalog writing --report .local/writer-review.json
    python tools/source_manager.py monitor --catalog writing
    python tools/test_source_manager.py

Plan, review-queue and monitor without --live are offline. Reports list due/disabled/manual/review/hold/cadence decisions. A live run requires both an explicit --live switch and automation_enabled=true in config/policy.json, plus individually enabled sources with valid approvals. Neither switch has been changed by this implementation.

## Onboarding and authorization

1. Review the exact HTTPS endpoint, organization and canonical ownership. Search results/upstream links are leads, not permissions. Check official terms, robots and any API/contract limits separately; confirm permission to collect and reuse metadata.
2. In a human-reviewed PR, update the source's proposed_method (html/api/rss for supported automatic transport; manual/search remain manual), access_status, reuse_status, reviewed_at, reviewer, terms_url, notes (include reviewed URL, permission basis and rate conditions), and enabled. Keep unapproved sources disabled. Regenerate the CSV export when registry entries change; JSON is canonical.
3. Start with a small allowlist. Link-only is never auto-fetched by this implementation. Expired (90 days), incomplete, future-dated or restricted approvals are blocked. Permission changes invalidate cached telemetry. Review redirects or holds before changing the endpoint/review record.
4. After separate approval of global live collection, run manually with --live and a small --limit. Check the report and source state. Do not create a scheduled live workflow until reviewed.

## Monitoring behavior

- State is stored separately from registry and opportunity status under ignored .local/ (atomic JSON replacement). Keep a durable private state volume or deliberately managed history before scheduling CI runs. Avoid concurrent writers to the same state path.
- Conditional GET with ETag / Last-Modified, SHA-256 raw and normalized text/JSON fingerprints, and separate last successful/attempt times. Navigation changes may trigger raw_changed; even raw-only changes are queued for review. Unchanged hashes do not establish truth or current eligibility.
- Retry transient failures in later runs (exponential delay, Retry-After where available); hold after the configured consecutive failure limit. 401/403/404/410/451 and redirects require review. Never infer opportunity closure from failed access.
- Only reviewed HTTPS DNS hostnames, public DNS addresses pinned to the TLS connection, no redirects/proxies/authentication, response size limit, bounded request budget and per-host pacing. Robots checked before collecting; unsupported/complex rules, explicit rate directives and unavailable robots except 404 require manual adapter review. Only plain prefix directives in a single agent group are supported, with longest matching prefix and deny on ties; encoded paths require a reviewed adapter. A throttled host is not contacted again in the same run. Robots permission is not a substitute for terms/reuse approval. No page bodies or secrets are stored.
- Runtime checks and socket timeouts are best-effort, not a hard process deadline; use an external timeout for future production jobs. DNS and slow streams can exceed a nominal runtime. HTML visible-text normalization is deliberately coarse; no JavaScript rendering, PDF/OCR, semantic evidence extraction, API pagination or authentication. Provider-specific rate and access constraints require a reviewed adapter. Raw changes are never ignored solely because text is unchanged.

## Outputs and downstream integration

Review-queue emits candidate source IDs, URLs and permission decisions. Monitor emits per-attempt statuses, hold flags and requires_reverification. The latter is a signal for a future extraction/verification queue, not evidence of publication readiness. For durable multi-run history, retain report JSON files in an approved operational store; this version preserves latest state only. No API key or external service required for offline operation.

## Verification

The GitHub Actions workflow runs existing foundation checks, mocked source-manager regression tests and an offline writing-plan smoke test. No CI test should fetch a provider. Tests cover disabled seeds, permission gates, global toggle, cadence, cache invalidation, 304, raw/semantic changes, 429, failures/holds, redirects, robots, public DNS, bounded catalog execution and atomic state. Live adapters and permissions still require a separate pilot review.
