# Changelog

All notable changes to **Unqueued** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Full backend implementation under `backend/` (read-only SQLite catalog service, hybrid semantic/lexical ranker, grounded 3-angle draft builder, conservative claim diffing, HMAC approval token verifier, and RFC 5322 `.eml` capture builder).
- Curated real Indian startup seed corpus under `data/seed/` with strict source provenance, dated signals, and sanitized contact categories.
- Offline CLI suite under `scripts/` (`import_catalog.py`, `audit_contacts.py`, `eval_rank.py`, `self_test.py`, `run.py`, `check_repo_hygiene.py`).
- Comprehensive `pytest` suite covering unit invariants, concurrent/idempotency probes, security boundaries, API contract schemas, and end-to-end flows.
- Public GitHub repository structure, CI pipeline, Render deployment manifest, architecture documentation, ADRs, runbooks, and release trackers.

## [0.3.0] - 2026-12-05

### Changed
- **Stateless Public API & Browser-Owned State**: Replaced server-side candidate profile, draft revision, and outbox database tables with a stateless FastAPI service and browser tab-scoped workspace state, eliminating multi-tenant PII storage on the server.
- **Client-Side PDF Parsing**: Standardized CV text extraction inside a browser `PDF.js` Web Worker with manual fallback so raw PDF files never upload to the backend.
- **Hybrid Semantic Matching**: Upgraded matching weights to `35 / 30 / 15 / 15 / 5` (adding a `5%` verified common-ground context signal) and added quantized CPU FastEmbed (`BAAI/bge-small-en-v1.5`) project similarity with precomputed catalog vectors and explicit lexical fallback.
- **5-Table Canonical Catalog**: Consolidated `sources` metadata directly into typed `evidence` provenance rows alongside `companies`, `founders`, `affiliations`, and `signals`, shipped via an immutable read-only SQLite artifact.
- **In-Process MIME Capture**: Replaced runtime Mailpit/Docker dependencies with deterministic in-process Python `EmailMessage` `.eml` generation protected by startup HMAC-SHA256 approval tokens bound to a fixed `.invalid` sink.

## [0.2.0] - 2026-12-05

### Added
- **Unknown-Aware Interval Math**: Formalized `[floor, upper]` (`L`, `U`) fit bounds and evidence coverage (`C`) so absent attributes never collapse to zero mismatch or trigger silent score renormalization.
- **Strict Claim Provenance & Safety Invariants**: Added conservative clause-level diffing, stale/revoked evidence revalidation, CR/LF header injection blocking, recipient-override rejection, and transactional SQLite `DELETE` journal + `PRAGMA foreign_keys = ON` guarantees.
- **Contact Audit & Unit Economics Framework**: Separated attribution (`published_named`, `published_shared`, `unresolved`), DNS configuration (`valid_mx`, `null_mx`, `a_fallback`, `unknown`), and controlled mailbox checks, plus cost-per-1,000 waterfall accounting retaining failed attempts.

## [0.1.0] - 2026-12-05

### Added
- Initial architecture and domain design for Indian startup discovery, founder affiliation verification, explainable candidate matching, grounded outreach drafting, and capture-only outreach tracking.
