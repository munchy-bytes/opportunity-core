# 02 · Opportunity data model

**Foundation v0.1.0 | Proposed | JSON Schema Draft 2020-12**

## Canonical entities
Organization (issuer, provider, funder, host) → Program (stable identity) → Opportunity (specific call/cycle or evergreen offer). Source registry records describe endpoints, not confirmed open opportunities. Evidence is captured separately within each opportunity as field-level observations. A catalog is a projection of this canonical data. One record may be relevant to multiple audiences; do not duplicate it simply because it appears in multiple views.

Schemas in `schemas/` are the normative structural contract. `tools/validate.py` implements cross-record and selected policy checks that JSON Schema cannot express. IDs are immutable opaque prefixed slugs; use registry mapping rather than recomputing IDs when a title changes. A new intake, campaign, position reference or region-specific offer gets a new opportunity ID under the same program where applicable. Never recycle archived IDs. Store schema version, code version, run ID and source evidence for reproducibility.

## Common field dictionary
| Field | Semantics |
|---|---|
| id, program_id, organization_id | Stable identifiers; resolve references to entity datasets |
| type, subtype | certification / writing / scholarship / phd; controlled subtype in details |
| title, summary, translations | Provider title, independently written factual summary; translations keyed by BCP 47 language tag |
| disciplines, audience | Controlled broad taxonomy; empty array means unknown, not universal |
| eligibility | Geographic scope, country codes, residency, education levels, restrictions; preserve source qualifiers |
| location | Host country/city and online, onsite, hybrid or unknown modality; distinct from eligibility |
| application | Official URL, application URL, instructions, published opening/deadline and start date |
| lifecycle | open, upcoming, rolling, closed, paused, expired, unknown; separate from verification/publishing |
| verification | unverified, automated, human_reviewed, needs_review; timestamps for attempted and successful checks |
| publication | candidate, published, quarantined, archived; reasons and archive date |
| evidence | Source ID, URL, locator, observed timestamp, JSON Pointer paths, paraphrased observation, supports/contradicts |
| details | Type-specific attributes below |
| discovered_at, updated_at | UTC RFC 3339 timestamps; discovery is not provider publication |

Null denotes unknown/not supplied; do not infer zero, unrestricted, or a specific deadline. Explicit `rolling` requires evidence of ongoing intake. An application deadline is represented as date-only or a timezone-aware timestamp, with kind `fixed`, `rolling`, `not_announced`, `unknown`. A date-only deadline remains date-only; expiry waits until the end of the source-local day if timezone is known, otherwise review rather than assume UTC. Keep application deadline, voucher claim deadline, exam redemption deadline, and intake start separate. Store monetary amounts in original ISO 4217 currency (not converted), nonnegative, using decimal arithmetic when calculating. A funding component identifies its unit (month, year, article, exam, total); gross and net must not be mixed. Preserve restrictions and included costs.

## Domain-specific details
| Catalog | Additional fields |
|---|---|
| Certification | Credential, exam code, category (exam, assessed professional certificate, voucher), offer class, original/final exam prices, mandatory additional costs, explicit provider discount, currency, code, claim and redemption deadlines, validity, renewal terms, assessment, purchase prerequisite |
| Writing | Compensation status, amount range and currency, unit, payment conditions, application route, content types, expertise, AI policy, rights policy, length |
| Scholarship | Academic/training/online/bootcamp/nanodegree/exchange category, education level, coverage type, tuition percentage, stipend, covered costs, renewal, selection and documents, explicit Lebanon access |
| PhD | Position/admission/scholarship/cotutelle category, institution/lab/supervisor, research topic, funding type, salary/stipend, tuition, application fee, duration, degree requirements, documents, start date and official position reference |

For financial details, unknown required costs block a definitive free label unless provider evidence explicitly establishes all mandatory costs are waived; optional prep materials and travel are disclosed separately. Scholarship full tuition is not fully funded unless living support and other required expenses are specified. Paid writing with confirmed compensation but undisclosed rate may be published as such; unconfirmed compensation never qualifies as confirmed paid. General admissions cannot be labeled funded unless funding is independently supported.

## Lifecycle and identity rules
Discovery → candidate → automated verification → publication or quarantine; human reviewer may resolve review queue. `published` requires `open`, `rolling` or `upcoming`, timely verification, supported critical claims and no blocking conflict. `archived` includes confirmed closed, expired or paused records; only confirmed reopen returns a record to active view. A failed fetch does not alter provider lifecycle; set verification to needs_review, retain last successful timestamp, and suppress active listing once stale. Historical records retain provenance and links but are excluded from active counts.

Deduplicate first by official external ID scoped to organization, then canonical URL plus cycle/offer/region; compare normalized titles, organization aliases, dates, research topics and other signatures. Fuzzy matches become human-review candidates, not automatic merges. Merge aliases and evidence; retain tombstones for removed IDs and redirects. Source URL canonicalization may remove known analytics parameters but never application tokens, query identifiers or meaningful fragments.

## Taxonomy and exports
Use `data/disciplines.json` as initial local taxonomy (all fields, not just technology). Country codes ISO 3166-1 alpha-2; use ISO 4217 for currency; IANA timezone names; language tags BCP 47. Add aliases in a reviewed version change. Schema migrations must document backwards compatibility and update fixtures. Canonical JSON is authoritative; derived CSV uses explicit null/unknown conventions, arrays serialized as JSON, and escapes spreadsheet formula prefixes; RSS uses stable IDs and publication dates; iCalendar includes only supported fixed deadlines. Exports must exclude secrets/private evidence. See examples for synthetic records, never deploy them.
