# Changelog

All notable changes to **Unqueued** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Full backend implementation under `backend/` (read-only SQLite catalog service, hybrid semantic/lexical ranker, grounded 3-angle draft builder, conservative claim diffing, HMAC approval token verifier, and RFC 5322 `.eml` capture builder).
- Curated 30-startup, 54-affiliation Indian startup seed corpus under `data/seed/` across 8 cities (`66.7%` non-Bengaluru, `83.3%` non-YC) with 168 reviewed evidence records, 30 signals, and sanitized contact audit metadata.
- Offline CLI suite under `scripts/` (`import_catalog.py`, `audit_contacts.py`, `eval_rank.py`, `self_test.py`, `run.py`, `check_repo_hygiene.py`).
- Comprehensive test suite across backend (`51/51` `pytest` passing, including unit invariants, `10,000` randomized interval property checks, `486`-draft word-budget verification across all `54` affiliations × `3` angles, `40`-thread capture concurrency, in-process TCP SMTP sink verification, CSS cascade guard, manifest idempotency, CLI/capacity guards, and API safety) and frontend (`5/5` Vitest + React Testing Library UI, boundary-aware fact extraction & PDF worker guardrail, and CSV sanitization specs).
- React 19 + Vite 6 + TypeScript frontend under `frontend/` featuring a lazy-loaded Three.js 3D globe (with `ResizeObserver` responsiveness and reduced-motion SVG fallback), scroll-controlled 4-chapter narrative, India hub map, browser `PDF.js` extraction Web Worker, explainable match breakdown drawer (`Escape`-dismissible), split-pane draft studio with live diff meter & cited sources, claim confirmation review with stale-token recovery, MIME inspector drawer, sanitized CSV export, and static replay snapshot fallback (`static-catalog.json`).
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
