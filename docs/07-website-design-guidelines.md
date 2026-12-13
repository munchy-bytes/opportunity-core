# 07 · Website design guidelines

**Foundation v0.1.0 | Proposed**

## Shared experience
Build fast static sites with no sign-in required, system light/dark theme, optional motion honoring `prefers-reduced-motion`, responsive layout and semantic HTML. Shared header: project identity, compact links to sibling catalogs, search, theme/language, contribute/about. Home: concise mission, last verified summary (not misleading global freshness), small featured/new/closing-soon sections and catalog directly accessible. Archive remains discoverable but not mixed with active results. Existing FreeDevCertifications memorial, links and identity are preserved; do not apply memorial to unrelated projects without explicit approval. Avoid intrusive popups and stock imagery.

## Listing card and detail page
Card: organization + title, discipline/type, cost/funding/payment label, application status, deadline (or explicit rolling/unknown), eligibility/location, last verification date and source link. Detail: concise independent summary, requirements, actual covered costs, remaining fees, timeline and official apply link, evidence/verification method, correction link. Preserve original currency and source-specific qualifiers; do not imply funding certainty. Show stale/archived clearly; disable misleading apply CTA where closed. Unknown = “Not specified”, not blank or zero. Distinguish provider verification and human review. Avoid artificial urgency, sponsored rankings and misleading discount percentages.

## Search and navigation
Shared search across titles, providers, tags, alternate spellings and translations; type-specific filters for discipline, country/eligibility, cost/funding, modality, level, status, deadline and verification freshness. Default sort relevant/soonest deadline as applicable with clear null handling; user can sort by date or amount only where comparable (same currency/unit). Show selected filter chips, clear filters and exact result count; facet counts should either reflect current filters or explicitly label global totals. Preserve filter state in query parameters. Grid/list views optional, mobile single-column; keyboard-friendly filter drawer. Free exams and discounts have separate URLs/views and clear nav. Search excludes quarantined data; archives can be separately searched. Offer iCalendar download only for known fixed deadlines, RSS and JSON/CSV exports with update timestamp.

## Individual visual identity (proposed)
| Catalog | Accent (light theme starting token) | Metaphor / layout |
|---|---|---|
| FreeDevCertifications | #9A4D00 | Preserve ByteLab/ByteWall/ByteOS and existing orange identity |
| Writer Opportunities | #6941A5 | Editorial notebook, bylines and concise compensation details |
| EduAccess Lebanon | #166534 | Accessible pathways, funding/eligibility-first cards, EN/AR/FR |
| PhD Navigator | #1D4ED8 | Research atlas, field/country filters, deadline list |

Neutral backgrounds and high-contrast text; accents are not the sole indicators of status. Test final color pairs, dark variants and focus rings; tokens above are proposals, not certified contrast results. Shared spacing scale 4/8/12/16/24/32 px, typography system fonts or self-hosted licensed fonts, consistent 16px minimum body target, compact cards, one primary action per card. Icons are decorative unless labeled. Use provider logos only when permitted; otherwise text or generic icon. No implication of endorsement.

## Accessibility and language
Target WCAG 2.2 AA (https://www.w3.org/TR/wcag/). Provide keyboard access, visible focus not obscured, skip link, correctly labeled controls, accessible names, semantic headings, live result-count status, responsive zoom/reflow, sufficient text/nontext contrast, reduced motion, no color-only cues and usable pointer targets. Test 320 CSS px, 200% zoom, keyboard-only, screen reader and RTL; automated axe/Lighthouse checks supplement manual testing. Arabic uses `lang=ar` and `dir=rtl` per language view; French/English use LTR; isolate mixed URLs and numbers using `bdi`, translate labels/filters and mark machine translations, retain original titles. Store language coverage explicitly; never present machine-translated legal eligibility as authoritative.

## Performance and privacy
Static assets, lazy-load nonessential images, compress, no required external tracking or heavy animations. Proposed budget initial JS <150KB gzipped per page excluding optional datasets; paginate/partition large catalogs; test low-end/mobile and slow network. Privacy-friendly analytics optional only after policy review; no applicant profile, location tracking or targeted ads required. Local-only bookmarks optional; clearly explain storage/reset. Link directly to official applications; external sites have their own privacy terms.

## Release checklist
Responsive and keyboard checks, screen-reader labels, filter counts and URL persistence, no expired entries active, no unknown-as-zero, translations and RTL, link validation, contrast review, reduced motion, public data export, archive behavior, accessible correction route and disclaimers. Keep existing URLs stable or use redirects. Do not claim WCAG conformance before audit.
