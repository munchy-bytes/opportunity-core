# 05 · Data quality and publication framework

**Foundation v0.1.0 | Proposed**

## Evidence contract
Critical claims include organization/title identity, subtype, application URL, lifecycle, eligibility, financial terms, deadline kind/date and domain-specific gate (credential assessment, compensation, Lebanon access, doctoral funding). Capture field-level JSON Pointers, source ID, URL, exact location (section, page, heading or posting ID), observation timestamp and short factual paraphrase; preserve contradicting observations too. Evidence must resolve to approved authoritative registry entry for published data. One first-party source can support several claims; independent verification means a fresh check by a separate logical process, not two agents agreeing on the same unsupported snippet. A second independent primary source is desirable when available, not a fabricated requirement. An AI-generated summary, cached search snippet or upstream list alone never qualifies. Automated evidence verification is not human review.

## Quality rules and severity
| ID | Check | Severity / action |
|---|---|---|
| DQ-01 | Valid schema, format and stable ID; resolved organization/program/source references | Block |
| DQ-02 | Critical claim has fresh authoritative supporting observation | Block |
| DQ-03 | Known funding/pay/fee values and currency/basis consistent; percentage in range | Block |
| DQ-04 | Source-supported lifecycle; opening precedes deadline; correct cycle/timezone | Block |
| DQ-05 | No unresolved contradictory critical claim | Quarantine |
| DQ-06 | No exact duplicate; ambiguous similarity reviewed | Block / review |
| DQ-07 | Correct project inclusion policy and free/discount/funding classifications | Block |
| DQ-08 | Required geographic/eligibility evidence; unknown never universal | Block |
| DQ-09 | Last successful verification within freshness threshold | Suppress active when stale |
| DQ-10 | Links valid, trusted redirect, safe URL; source access and reuse approved | Review/block |
| DQ-11 | Description, translations, optional fields and accessible metadata quality | Warning unless materially misleading |
| DQ-12 | No private data, secret tokens, unauthorized copyrighted content | Block and incident review |
| DQ-13 | Archived record has reason/date; no closed listing in active export | Block |

## Verification and freshness
Proposed TTL: time-limited offers and PhD/scholarship calls 7 days; deadlines within 7 days recheck daily; evergreen certifications and writing programs 30 days, with twice-weekly writer discovery; upcoming/rolling intake must have official confirmation. Apply shortest relevant TTL. Run deterministic deadline checks daily; use source timezone when known. For date-only/no-timezone, do not mark expired early: send review or suppress active at end of conservative window; do not invent time. Last checked and last verified are distinct. A link returning HTTP 200 is not proof of validity. If access fails, preserve last successful record, annotate source failure and schedule retry. Stale records leave active export, not automatically archived. Closed/expired/paused supported by provider evidence or unambiguous elapsed deadline → archived. Reopening requires fresh evidence.

## Gate decision
Candidate data first; schema validation, domain rules, reference integrity and dedupe; verify critical claims against original source; compare previous snapshot; block conflicts and unsafe changes. During pilot every publication PR is reviewed by maintainer. Later, only explicitly approved low-risk updates may auto-merge after CI passes; new sources, changed funding/eligibility/deadline, licensing, mass deletions and schema/policy changes require human approval. No numeric AI-confidence score can override missing evidence. A failing gate never deploys; previous last-known-good snapshot remains available. If an important error is found in live data, immediately suppress affected item, issue correction and retain audit history.

## Metrics and audits
Track `critical_evidence_coverage = supported critical claims / applicable critical claims`, schema pass rate, verified-within-TTL rate, exact duplicates, unresolved conflict count, failed fetches per source, expected versus completed runs, median correction age, manual review queue and cost/run. Use denominators and report no-data separately. Targets: 100% structural validity and critical evidence in published subset; zero unresolved material contradictions; 100% explicit verification dates. Weekly sample (proposed 10% or 10 records, whichever larger, capped at catalog size) stratified across types, sources and recent changes; manually compare source facts, record errors and fix recurring extraction failures. Monthly coverage by discipline/country/audience, source access audit and rollback exercise. Report measured results, not estimated confidence. CI starter tests are not the full production evidence verifier.

## Corrections and incidents
Triage critical scam, privacy or material funding/deadline errors promptly; disable record or collector, preserve non-sensitive history, document correction and review root cause. Routine corrections via public issue/PR with supporting link; private/security reports via designated channel once set. Never publish private screenshots or applicant documents. Maintain changelog and a source-specific failure record; review policy monthly during pilot.
