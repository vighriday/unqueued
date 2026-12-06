# Unqueued Documentation Index

Welcome to the technical documentation for **Unqueued**.

## Architecture & Core Design
- [DESIGN.md](../DESIGN.md) — Executive system design and guarantees
- [System Overview](architecture/system-overview.md) — Module boundaries, port contracts, and runtime flow
- [Canonical Data Model](architecture/data-model.md) — 5-table SQLite schema, CSV contracts, provenance, and freshness rules
- [Ranking & Drafting Engine](architecture/ranking-and-drafting.md) — Hybrid `35/30/15/15/5` scoring math, edit diffing, and MIME capture
- [Founder Email Engine](architecture/email-engine.md) — Stage 0–4 waterfall, SMTP `RCPT` check, tiers and receipts, exclusions, measured results and cost per 1,000

## API Integration
- [HTTP API v1 Contract](api/contract.md) — Endpoint reference, exact payloads, error shapes, and frontend integration guidelines
- [OpenAPI Schema](api/openapi.json) — Machine-readable schema exported from FastAPI (for TypeScript codegen)

## Architecture Decision Records (ADRs)
- [ADR 0001 — Stateless API & Browser-Owned Workspace](adr/0001-stateless-api-and-browser-owned-workspace.md)
- [ADR 0002 — Read-Only SQLite Catalog & Rollback DELETE Journal](adr/0002-sqlite-readonly-catalog-and-delete-journal.md)
- [ADR 0003 — FastEmbed CPU Hybrid Ranking with Lexical Fallback](adr/0003-fastembed-cpu-hybrid-ranking-with-lexical-fallback.md)
- [ADR 0004 — HMAC-Signed MIME Capture & Isolated Self-Test CLI](adr/0004-hmac-signed-mime-capture-and-isolated-self-test.md)

## Operational Runbooks
- [Catalog Curation & Import](runbooks/catalog-curation.md) — Sourcing rules, entity reconciliation, and validation pipeline
- [Contact Discovery & Audit Methodology](runbooks/contact-audit-methodology.md) — Contact model, Stage 0–4 waterfall summary, and unit economics formulas
- [Local & Render Deployment](runbooks/local-and-render-deployment.md) — Local runner, Render configuration, and static fallback guidance

## Trackers & Evaluation
- [Release Readiness Tracker](trackers/release-readiness-tracker.md) — Verification matrix across core capabilities, safety checks, and invariants
- [Data & Contact Audit Tracker](trackers/data-and-audit-tracker.md) — Live catalog distribution, founder email engine results, and unit economics
- [Ranking & Draft Grounding Evaluation](eval/ranking-and-draft-eval.md) — Held-out ranking metrics, latency benchmarks, and claim audits
