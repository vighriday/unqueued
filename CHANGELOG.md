# Changelog

All notable changes to **Unqueued** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.5.0] - 2026-12-07

### Added
- **Founder email engine** (`scripts/find_emails.py`, `scripts/email_engine/`): an operator-only waterfall that reads each company's own pages (robots.txt obeyed, Cloudflare-encoded addresses decoded, grievance officer contacts) and its DMARC and SOA records, learns the company's address format, and asks the company's mail server whether a mailbox exists over SMTP `RCPT` (random catch-all probe first, one session per mail domain, at most 10 `RCPT`, `MAIL FROM:<>`, never `DATA`). Each founder gets a tier (`verified`, `published`, `likely`, `guess`, `shared`, `none`, `stale`) with fixed-wording receipts; public output refuses any value containing `@`, and full addresses stay in gitignored `data/private/`. See [the engine notes](docs/architecture/email-engine.md).
- **Alternate mail domains**: an address at another domain on a company's own pages (free mail, email vendors, helpdesks and asset-like names excluded) marks up to 2 more mail domains per company, each checked in its own session with its own catch-all answer, and a `mail_domain` receipt says so.
- `find_emails.py --recheck DOMAIN[,DOMAIN...]` runs the network stages only for the listed companies; every other company keeps its cached rows exactly. Also `--offline`, `--no-smtp`, `--update-seed` and a private suppression list.
- API: `tier`, `mailbox` and `receipts` on the dossier's `contact`, `contactTier` on company founder rows, and `emailEngine` on `GET /api/v1/catalog/stats` (tiers, waterfall, mailbox mix, providers, leave-one-out accuracy, calibration, timing, sessions, cash spent and the pre-engine baseline). No address in any of them.
- UI: the dossier shows how each founder contact was found and checked; the data page reports the engine's results with a cost-per-1,000 calculator; the landing page explains how a founder's email is found.
- README graphics generated from the manifest by `scripts/build_readme_graphics.py`.
- `check_repo_hygiene.py` fails on any address at a catalog company's domain in a tracked file.

### Changed
- **Design upgrade**: an Instrument Serif display face for headlines and figures, film grain, glows, glass and one card material; a frosted pill nav on the landing page, a frosted top bar and sidebar in the workspace, one page header across the app pages, a compact one-row top bar on phones and a brand focus ring. Only the wordmark weight of Plus Jakarta Sans is loaded.
- **CV skills come from the CV itself**: from its own skills section and from "using X, Y" phrases, so any skill is proposed (up to 40), not only those on a fixed list.
- Contact evidence republished from the engine (`method = engine_v1`) as release `rel_20261206_12849641`.
- Deployment docs: deploy with the Render Blueprint (`render.yaml`); the live instance runs at https://unqueued.onrender.com, kept awake by an uptime monitor on `/api/v1/health`.

### Fixed
- An open tab reloads once when a redeploy removes the page chunk it asks for, instead of failing to load the page.
- `HEAD /api/v1/health` answers `200` (it was `405`), so uptime monitors using their default method see the service as up.
- An alternate mail domain must carry the company's name, so an outside firm named on a privacy page (an EU representative, say) is never taken for the company's mail domain or asked about its founders.
- Two likely contacts cached from before receipts were recorded were rechecked: their trail now shows the common-pattern receipt, and the data page splits likely into 6 learned from the company's own addresses and 2 backed by a profile picture.

### Measured
- Founder emails: 25 of 54 founders with a confirmed (18) or published (7) address, up from 2 of 54 before the engine; 8 likely, 20 best guess, 1 shared inbox only. 32 mail-server sessions, 0 emails sent, ₹0 in paid APIs. First format guess right for 6 of 8 known addresses (top 3: 7 of 8).
- Ranking unchanged: Precision@5 0.68, nDCG@5 0.736.
- Tests: 392 `pytest` and 64 Vitest.

## [0.4.1] - 2026-12-06

### Added
- **Send a test to yourself** from the outreach tracker: the captured note opens in your own mail app (or Gmail's compose screen) addressed to you, with no server mail, credentials or API key. The address is kept in memory only.
- CV extraction reads employers from "Company — Role" and "Role | Company" experience headers, skipping the CV's own name line.
- README rebuilt for first-time readers: a captioned walkthrough, a screen gallery, an animated globe, the data-sourcing and founder-email method in plain language, costs, honest results and limits.

### Fixed
- The email inspector showed quoted-printable escapes (`=E2=80=99`, soft line breaks); bodies are now decoded for reading while the `.eml` keeps the exact bytes.
- Landing-page stats now line up when a label wraps, and unknown routes get a "Page not found" title.

### Measured
- Tests: 99 `pytest` and 35 Vitest.

## [0.4.0] - 2026-12-06

### Security
- **Closed an arbitrary file read in the SPA fallback.** The catch-all route exposed its dist directory and index file as query parameters (`GET /anything?_index=/path`). Both are now bound in a closure, with containment and traversal tests.
- **Response hardening.** CSP (same-origin scripts, no `eval`, `frame-ancestors 'none'`), `X-Frame-Options`, COOP and `Permissions-Policy` on every response, including early `403`/`413` rejections; hashed assets cache as immutable while `index.html` and `/api` stay uncached.
- **Review no longer trusts the client's claim map.** `/drafts/review` regenerates the deterministic clause bank from confirmed facts and live evidence, and the signed digest now binds the claim manifest, `issuedAt` and `expiresAt`.

### Added
- `GET /api/v1/catalog/companies` and a `hub` match filter (Delhi NCR = New Delhi + Gurugram + Noida); the static snapshot ships the company list for offline mode.
- India hub map and globe built from Natural Earth admin-0 boundaries (India point-of-view edition) by `scripts/build_geo_assets.py`, with keyboard-operable pins, live per-hub counts and a "rank this hub" deep link.
- Workspace pages: drafts index, outreach tracker (status timeline, notes, `.eml` inspect/download, formula-safe CSV), data transparency page (count reconciliation and an interactive cost model), 404 page and lazy-loaded routes.
- CV extraction proposes past employers ("role at Company"), matches hyphenated skills (`PostgreSQL-backed`) and derives readable project titles; per-kind caps keep projects from being crowded out.
- Profile review grouped by fact kind with per-group and global confirm, duplicate skipping, drag-and-drop PDF input, editable projects and an evidence-readiness bar tied to the ranking weights.
- Independent ranking labels (`data/eval/ranking_labels.json`), company-level Precision@5 / nDCG@5, warm latency percentiles and a `--fail-on-regression` CI gate.
- `scripts/export_openapi.py --check` and `ruff format --check` in CI.

### Changed
- Evidence `source_family` must match its URL host; discovery listings are stored as separate rows; release IDs are content-addressed over LF-normalised CSV bytes (`rel_20261205_e78b9a6f`, 185 reviewed evidence rows).
- Drafts are written in plain language: signals by kind, the candidate's projects quoted verbatim, skills named only when confirmed and shared with the company stack, and a 70–130 word fitter. Sentences that combine founder evidence and the candidate's facts are marked `[1][2]`.
- Model or vector failures degrade the whole request to a labelled `lexical` mode with a `modeReason`; filters and preferences match whole words.
- Workspace session storage moves to `unqueued_workspace_v2`, migrating the previous format.

### Fixed
- The PDF.js worker failed to load on Windows (`.mjs` served as `text/plain`) and crashed on its own handshake messages; line structure is now rebuilt so bullet-level projects are detected.
- Citation markers no longer leak into the captured email body.
- Reset, "load sample" and "start a new profile" ask before discarding drafts; dialog backdrops no longer expose an unlabeled second button; checkboxes no longer render as circles.
- The draft editor grows with its text, and the review stepper shows capture as the active step once a draft is approved.

### Measured
- Ranking: Precision@5 0.68 and nDCG@5 0.736 on five independently labelled profiles. The 0.8 Precision@5 target is not yet met and is documented as such.
- Tests: 99 `pytest` and 29 Vitest.

## [0.3.0] - 2026-12-05

### Added
- Full backend implementation under `backend/` (read-only SQLite catalog service, hybrid semantic/lexical ranker, grounded 3-angle draft builder, conservative claim diffing, HMAC approval token verifier, and RFC 5322 `.eml` capture builder).
- Curated 30-startup, 54-affiliation Indian startup seed corpus under `data/seed/` across 8 cities (`66.7%` non-Bengaluru, `83.3%` non-YC) with 168 reviewed evidence records, 30 signals, and sanitized contact audit metadata.
- Offline CLI suite under `scripts/` (`import_catalog.py`, `audit_contacts.py`, `eval_rank.py`, `self_test.py`, `run.py`, `check_repo_hygiene.py`).
- Comprehensive test suite across backend (`51/51` `pytest` passing, including unit invariants, `10,000` randomized interval property checks, `486`-draft word-budget verification across all `54` affiliations × `3` angles, `40`-thread capture concurrency, in-process TCP SMTP sink verification, CSS cascade guard, manifest idempotency, CLI/capacity guards, and API safety) and frontend (`5/5` Vitest + React Testing Library UI, boundary-aware fact extraction & PDF worker guardrail, and CSV sanitization specs).
- React 19 + Vite 6 + TypeScript frontend under `frontend/` featuring a lazy-loaded Three.js 3D globe (with `ResizeObserver` responsiveness and reduced-motion SVG fallback), scroll-controlled 4-chapter narrative, India hub map, browser `PDF.js` extraction Web Worker, explainable match breakdown drawer (`Escape`-dismissible), split-pane draft studio with live diff meter & cited sources, claim confirmation review with stale-token recovery, MIME inspector drawer, sanitized CSV export, and static replay snapshot fallback (`static-catalog.json`).
- Public GitHub repository structure, CI pipeline, Render deployment manifest, architecture documentation, ADRs, runbooks, and release trackers.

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
