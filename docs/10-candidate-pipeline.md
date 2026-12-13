# 10 · Candidate intake and review readiness

The first offline adapter uses the source registry as discovery input. It creates unverified writer leads, not active opportunities. It never imports historical compensation figures or infers application status. The original MIT-licensed CommunityWriterPrograms repository is credited in THIRD_PARTY_NOTICES.md.

## Run locally

    python tools/candidate_pipeline.py writer-leads --as-of 2026-12-14T00:00:00Z --output .local/writer-candidates.json
    python tools/review_gate.py --bundle .local/writer-candidates.json --output .local/writer-review.json
    python tools/test_candidate_pipeline.py

All output stays under ignored .local/. No network request, API key, live collection or production catalog write occurs. CI exercises these commands offline.

## Structured extraction interface

An extractor (human, deterministic adapter or future LLM) returns a JSON array of envelopes, each with program, opportunity (existing schemas), explicit stable cycle_key, extracted_by and origin (registry_lead, provider_observation, synthetic). The intake command accepts this array with --input and produces a bundle. It normalizes text and URL identity conservatively, assigns stable hash IDs using organization/type/provider identity and explicit cycle key, validates schemas, removes exact duplicates and excludes conflicting records instead of guessing. Do not derive cycle keys from changing deadlines. Different cycles remain separate. Similar titles/URLs across different providers or aliases require human entity matching; fuzzy matching is not implemented. An extract must preserve nulls and evidence, never auto-promote.

## Review readiness

Review files are arrays of explicit approval records: opportunity_id, decision (approve), reviewer, reviewed_at (RFC3339), candidate_hash and source_hashes (source_id -> SHA-256 canonical JSON). Reviewers must independently inspect original sources and field-level evidence, not accept a model's summary as proof. The review gate blocks discovery/synthetic records, missing or stale reviews, same extractor/reviewer, changed candidates or sources, contradictions, cross-provider/nonprimary evidence, incomplete permissions and failing publication rules. It simulates promotion only in a temporary dataset; the output is a readiness decision, never a public catalog. Reviewer identity strings are not authenticated signatures; maintainer PR review remains mandatory.

## Limits and pilot gate

No live search or AI extraction adapter is implemented in this iteration. Source permission reviews, semantic verification, durable state, trusted review identity and publication/export automation require later approval and work. Do not commit private evidence bodies, applicant data, credentials or synthetic fixtures to a public catalog. Keep actual source permissions and global collection switches unchanged until authorized.
