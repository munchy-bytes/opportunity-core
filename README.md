# Open Opportunities — superseded proposal

> **Community coordination has moved to the [Munchy Bytes community hub](https://github.com/munchy-bytes/munchy-bytes.github.io).** Please open [community issues](https://github.com/munchy-bytes/munchy-bytes.github.io/issues) there. This repository preserves the original proposal, schemas and research for reference. The active projects maintain their own data and policies.

## Original foundation package

**v0.1.0 · 14 December 2026 · Draft for maintainer approval**

The shared foundation of the proposed Open Opportunities community initiative, hosted by [Munchy Bytes](https://munchy-bytes.github.io/), an independent community initiative for open knowledge, accessible learning and professional growth. This is a bootstrap implementation, not a deployed collector or a verified catalog. Project names and policies remain drafts. Existing projects remain unchanged.

## Read first

| Document | Purpose |
|---|---|
| [01 Initiative Charter](docs/01-initiative-charter.md) | Mission, scope, governance and launch gates |
| [02 Opportunity Data Model](docs/02-opportunity-data-model.md) | Entities, common fields, domain extensions and lifecycle |
| [03 Source Registry](docs/03-source-registry.md) | Source hierarchy, onboarding and collection strategy |
| [04 Inclusion/Exclusion Policies](docs/04-inclusion-exclusion-policies.md) | Eligibility rules for four catalogs and free/discount separation |
| [05 Data Quality Framework](docs/05-data-quality-framework.md) | Evidence, rules, freshness, publication and corrections |
| [06 Automation Architecture](docs/06-automation-architecture.md) | Hybrid automation, schedules, security, failure handling |
| [07 Website Design Guidelines](docs/07-website-design-guidelines.md) | UX, shared components, accessibility and individual identities |
| [08 Open Data and Contribution Policies](docs/08-open-data-contribution-policies.md) | Rights, attribution, contributions and moderation |

## Machine-readable starter files

- `schemas/`: eight JSON Schema Draft 2020-12 schemas (organization, program, source, opportunity and four type-specific detail schemas). The example.org `$id` namespace is intentionally a placeholder; the validator resolves references locally.
- `data/`: 136 seed source endpoints, 133 organization records, 22 discipline terms, empty program/opportunity catalogs, and a CSV source export. 44 writing, 31 scholarship, 31 PhD, 30 certification endpoints. 43 provider links from upstream, 17 official/relevant pages surfaced in search, 2 repository sources inspected, 74 candidate endpoints. These are discovery leads, not verified open opportunities; all sources disabled, terms/access/reuse unknown. The `website` field on organization seeds is a starting URL, not necessarily the canonical home page; review at onboarding.
- `examples/`: four synthetic candidate opportunity records, with associated fictitious entities. Never deploy examples.
- `config/`: proposed schedules, limits, search queries and policies; automation disabled.
- `tools/`: offline schema and starter policy checks, plus regression tests.
- `templates/`: example issue submission forms in Markdown; starter GitHub issue templates are installed under `.github/ISSUE_TEMPLATE/`.
- `THIRD_PARTY_NOTICES.md`: exact upstream MIT notice and provenance.

## Local validation

Requires Python 3.10+ and the dependencies in `requirements.txt`. From this folder:

```sh
python -m pip install -r requirements.txt
python tools/validate.py --dataset data
python tools/validate.py --dataset examples --as-of 2026-12-14T12:00:00Z
python tools/test_validator.py
```

The starter validator checks structure, references, selected status/financial/evidence rules and freshness, not the truth of provider claims. It does not fetch websites, verify evidence semantically, perform fuzzy matching, deploy or send notifications. Production needs complete policy checks, source adapters, access and licensing review, CI/PR workflows, review logs, live testing and integration with existing catalog data. In particular, a validator pass alone is never publication authorization.

## Source Management Engine

The first source-manager implementation is documented in [the source management guide](docs/09-source-management-engine.md). Run `python tools/source_manager.py plan` for an offline readiness report, or `python tools/source_manager.py review-queue --catalog writing` for the writer pilot review backlog. Live collection is disabled globally and per source. The monitor stores private local telemetry separately; it never publishes opportunities.

## Candidate intake and review readiness

See [candidate pipeline documentation](docs/10-candidate-pipeline.md). The offline writer adapter converts registry leads into unverified candidates, and the independent review gate produces a fail-closed readiness report. No historical payment figures or open-status claims are imported, and no records are published. Live extraction and source approvals remain outstanding.

## Next decisions

Ownership is Munchy Bytes. Review the umbrella name, license scope, review roles, private contact channel and budget; then approve a small source allowlist and pilot writer discovery with a human-reviewed PR. See [implementation roadmap](ROADMAP.md). Preserve attribution to upstream and consider upstream contributions. Keep existing FreeDevCertifications automation unchanged until a migration is approved. The existing repository MIT license is preserved; additional documentation/data licenses are still proposals. The CI workflow performs offline validation only. No new collection schedules are active.

## References

- [CommunityWriterPrograms upstream](https://github.com/malgamves/CommunityWriterPrograms), [MIT license](https://github.com/malgamves/CommunityWriterPrograms/blob/master/LICENSE), [HadiFadl fork](https://github.com/HadiFadl/CommunityWriterPrograms).
- [FreeDevCertifications](https://github.com/munchy-bytes/FreeDevCertifications/).
- [JSON Schema specification](https://json-schema.org/specification); [WCAG 2.2](https://www.w3.org/TR/wcag/).
- [AUB scholarships](https://www.aub.edu.lb/advancement/Pages/Current-Scholarships.aspx), [LAU deadlines](https://www.lau.edu.lb/apply/deadlines.php), [USJ financial aid](https://usj.edu.lb/fr/aide), [LASeR](https://laser-lb.org/scholarship-programs/), [UNHCR Lebanon](https://help.unhcr.org/lebanon/en/welcome/education/scholarship-opportunities/), [Amideast](https://www.amideast.org/lebanon/find-a-scholarship), [EURAXESS](https://euraxess.ec.europa.eu/jobs/search), [DAAD](https://www.daad.de/en/studying-in-germany/phd-studies-research/finding-a-phd-position/), [Microsoft student discounts](https://learn.microsoft.com/en-us/credentials/certifications/student-discounts), [AWS certification benefits](https://aws.amazon.com/certification/benefits/). See registry for other endpoints and review status.
