# 03 · Source registry and discovery strategy

**Foundation v0.1.0 | Proposed**

`data/sources.json` is the canonical seed registry; `data/sources.csv` is a convenience export. These are leads and endpoints, not a catalog of verified opportunities. `data/organizations.json` contains associated organizations. A source's listing in the registry is not authorization to scrape. Every seed is deliberately disabled for automated fetching until access and reuse are reviewed. No current application or price claim is asserted.

## Source hierarchy
- Primary: official issuer, university, funder, publisher, or employer page, signed/public official announcement or provider-authorized application portal. A provider-authored listing on a platform may be primary for the particular claim if authorship is confirmed.
- Discovery: institutional directories, public aggregators, community repositories, official general homepages, search results, newsletters and social channels. Locate first-party evidence before publishing. An aggregator is never sufficient by itself for material claims.
- Untrusted: reposts, anonymous forums, unsolicited messages, shortened/untraceable links, AI summaries. Treat as leads only; quarantine suspected scams.

Registry fields: stable source ID, organization ID, URL, catalog domains, trust role, scope/country, source kind, proposed collection method, cadence, discovery provenance, URL review state, access status, reuse status, operational state, review notes, last check, last success, fingerprint. Access and reuse are distinct decisions. Official website identity is not an endorsement or an approved extraction license. Keep source-health telemetry separate from provider application status.

## Seed priorities
Certifications: start with existing FreeDevCertifications and official issuer catalogs, exams, educator/student discounts, event and voucher pages; expand beyond IT to finance, quality, project management, education, marketing, logistics, healthcare and engineering. Ordinary course completion is excluded in this catalog. Writer programs: upstream GitHub README is a discovery seed; listed provider URLs are candidates to reverify for cash compensation, current acceptance and eligibility. CodingSight and other email-only routes require a public official contact/application confirmation; third-party hosted forms need confirmation from the publisher. Lebanon: cover public/private universities, regional campuses, NGOs, government, international organizations, vocational providers and online scholarship initiatives; search English/Arabic/French. PhD: combine institutional admissions and career portals with research networks and authorized databases across continents; track all major discipline groups and avoid Europe-only coverage.

## Discovery query families
Store reusable queries in `config/discovery-queries.json`. Rotate by region, discipline, source and language. Search with current application year and next intake (not a hard-coded year), official domain terms, and date windows; include recurring and new sources. Example: `site:edu.lb (scholarship OR financial aid) application`; `منح دراسية لبنان التسجيل`; `bourses formation Liban appel à candidatures`; `funded doctoral position humanities [country]`; `write for us paid technical tutorials`; `certification exam voucher [discipline]`. Search-result snippets are discovery, not evidence.

## Onboarding checklist
1. Establish organization identity and canonical URL; check redirects and official link to hosted forms.
2. Review provider terms, robots directives, API/license conditions, and allowed rate. Record review date, evidence URL and reviewer. Do not circumvent access restrictions or authentication. Default to manual link-only where unclear.
3. Choose permitted API/feed first, HTML second; store minimal observations and sanitized content hash, never full copyrighted pages in public repository.
4. Set language, cadence, rate limit and parser test; validate representative sample against visible source.
5. Enable source only after maintainer approval; periodic review for terms changes and source failures.

## Monitoring
Cache ETag/Last-Modified when supported; use semantic hashes after excluding navigation and noisy timestamps. Recheck evidence when changed and periodically even if hash stable. Keep last successful check separate from last attempt. 404 may indicate moved pages; 429 respects Retry-After; 403/robots/terms restrictions disable collector pending review. Never interpret failed access as closed applications. Deduplicate sources by canonical URL and organization; record redirects rather than replacing history silently. Source discovery and access review backlog are tracked separately.

## Coverage and limitations
Seed counts are reported in README. URL status `search_indexed` means relevant official page was surfaced in web research on 2026-12-14; `upstream_listed` means URL was present in the upstream README; `candidate` means proposed starting endpoint, not checked in this preparation. `repository_checked` refers to GitHub connector metadata/content. Neither search nor repository review establishes current program eligibility, price, deadline, crawling rights or source availability. No automation has run against these sources. Prioritize broad coverage and validate before activating.
