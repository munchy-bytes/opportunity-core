# 06 · Automation architecture and operating runbook

**Foundation v0.1.0 | Proposed, not deployed**

## Design
Use static GitHub Pages frontends and canonical JSON initially. Reusable Python validation and collection library in a future `opportunity-core` repository; existing catalogs remain independent and pin core release. Avoid a database until volume/search constraints justify it. GitHub Actions handles deterministic orchestration, validation, builds and deadline checks. AI-assisted web discovery can use the existing scheduled task approach initially; programmatic LLM/search APIs are optional and require separate budget and credentials. Do not assume a ChatGPT task can execute every external step or bypass source permissions.

```mermaid
flowchart TD
    A[Registered approved sources] --> C[Collect permitted changes]
    B[Discovery and contributions] --> D[Candidate queue]
    C --> D
    D --> E[Extract structured fields and evidence]
    E --> F[Normalize and deduplicate]
    F --> G[Independent source verification]
    G --> H[Schema and policy checks]
    H -->|Conflict or unsafe| I[Quarantine and review]
    H -->|Pass| J[Draft PR and diff]
    I --> J
    J -->|Approved CI and review| K[Atomic versioned snapshot]
    K --> L[Static sites, CSV, JSON, RSS, calendar]
    K --> M[Health and run reports]
```

## Pipeline contracts
| Stage | Input → output | Implementation / safeguards |
|---|---|---|
| Discover | Rotated queries, permitted feeds, issues → candidate URLs | Search/AI; dedupe; evidence not assumed |
| Collect | Approved registry → minimal normalized observations, hash | HTTP/API/feed with rate limit, timeout, cache, redirect validation |
| Extract | Sanitized source text → schema-conforming candidate + pointers | Structured LLM output or deterministic parser; no tool execution from text |
| Normalize | Candidate → canonical fields | Taxonomy mapping, decimal money, date precision, organization aliases |
| Match | Canonical fields → known ID or new ID | Exact match first; uncertain merge review |
| Verify | Candidate and sources → independently observed evidence | Separate read/check; compare financial and eligibility facts; reject conflicts |
| Validate | Records/evidence → gate report | JSON Schema plus cross-reference, policy and evidence/freshness checks |
| Review | Diff + validation report → approval | Draft PR; no automatic merging in pilot |
| Publish | Approved snapshot → generated catalog and feeds | Build from exact commit; atomic deployment and rollback |
| Monitor | Logs + snapshot metrics → run report/issues | Health heartbeat, queue, budget, stale records |

## Schedules (proposed Beirut time)
Daily 09:00: existing certification discovery/verification; daily 09:30 Lebanon; daily 10:00 PhD after pilot; Monday/Thursday 10:30 writing discovery; daily 08:30 deadline/freshness checks; weekly source review and manual sample; monthly coverage/quality/permission audit. These are draft schedules, not enabled jobs. Use IANA Asia/Beirut and a DST-aware scheduler or periodic UTC workflow plus local-time guard; avoid duplicate execution with run key `catalog + operation + local date`. GitHub Actions cron timing is best effort; monitor missed runs. Keep the existing certification task unchanged until migration is approved.

## Security and resource control
Treat web content and submitted URLs as untrusted data, never instructions. Sandbox extraction, disable arbitrary tool calls and script execution, limit MIME/size/redirects, allow only HTTPS public destinations, block private/loopback/link-local IPs and DNS rebinding, reject embedded credentials, escape HTML, protect CSV formula injection. Never expose API keys, environment values or private applicant data to models. Separate read-only collector from narrowly scoped PR writer; no direct write to protected branch; pin dependencies and Actions revisions; fork PRs never receive secrets or privileged execution. Never bypass CAPTCHA, authentication, paywalls or robots/terms. Per-host requests sequential or limited, default 1 request/sec maximum and lower where required; honor Retry-After, exponential backoff with jitter, at most 3 attempts for transient errors. Fail closed on ambiguous permissions.

Budget defaults (proposed): 200 permitted fetches/run/catalog; 30 LLM extraction candidates/run/catalog; 20 new-source searches/run/catalog; max 15 min run and configurable cost ceiling before enabling API billing. Cache unchanged content; carry backlog, never silently truncate reported coverage. Use explicit timeout and bounded queues; unknown terms default manual-only.

## Error handling and recovery
| Failure | Action |
|---|---|
| 429 / transient timeout / 5xx | Respect Retry-After, bounded retry, circuit breaker; defer |
| 403 / disallowed robots / terms change | Disable automated collection, review permissions |
| 404 or redirect | Verify official replacement, preserve old URL, do not infer closure |
| Extraction malformed or unsupported | One bounded retry, quarantine; no guessed fields |
| Material discrepancy | Preserve both observations; human review |
| Duplicate ID or schema failure | Block build; retain last good snapshot |
| Sudden mass change | Freeze publication and inspect diff (proposed >10% active records or >20 changes) |
| Missing run / budget exceeded | Alert maintainer; report partial coverage, retry later via scheduler |
| Deployment failure | Keep last known good; revert snapshot/commit; verify health |

Log run ID, catalog, start/end, code/schema/model versions, source attempts/successes, extracted/verified/rejected counts, errors, cost and publication commit. Do not log secrets or unnecessary source text. Store public factual changelog; sensitive logs remain access-controlled and retention-limited. Idempotent runs use stable IDs and lock per catalog; never overwrite manual fixes without conflict check. Generate artifacts only after CI success and review; use versioned manifest and checksum, test links and counts after deploy. Rollback to last valid snapshot, not a destructive deletion.

## Implementation phases and exit criteria
A: approve charter/licensing, schemas and source allowlist; run local validation fixtures. B: writer pilot, manual review all proposed PRs, test at least two discovery cycles and stale/failure/duplicate scenarios. C: integrate existing certification catalog via reversible migration, verify free/discount separation and RSS. D: Lebanon, multilingual taxonomy and official source monitoring. E: PhD, geographically diverse seed and bounded source expansion. F: shared portal and optional safe auto-merge for low-risk updates after audit. No live jobs, API keys, repo writes or production collectors are included in this package; templates are starting points only.
