# Unqueued — System Design & Engineering Specification

> **Status**: Active implementation. Metrics and evaluation outputs are populated in [docs/trackers/](docs/trackers/release-readiness-tracker.md) and [docs/eval/](docs/eval/ranking-and-draft-eval.md) strictly from executed runs.

## 1. Product Goal & Design Principles

**Unqueued** helps early-career candidates in India identify relevant startup founders, understand verifiable timing signals, draft evidence-cited outreach messages, and execute safe test captures before ever contacting a real person.

Core design principles:
1. **Truthful Uncertainty**: Missing evidence stays `unknown` (`null`), producing explicit `[floor, upper]` fit intervals and evidence coverage percentages rather than silently imputing zeros or fabricating confidence.
2. **Claim-Level Grounding**: Generated outreach clauses trace to confirmed candidate facts and reviewed catalog evidence rows. Candidate edits that introduce ungrounded factual claims are detected via conservative clause diffing and require explicit user confirmation or removal prior to approval.
3. **Stateless Public API**: The backend persists no candidate resumes, profiles, drafts, or outreach histories. Browser tabs own candidate state in memory (with opt-in `sessionStorage` and explicit reset).
4. **Defense-in-Depth Safety**: The public web service has zero SMTP capabilities. Test capture builds deterministic RFC 5322 `.eml` payloads addressed strictly to an `example.invalid` sink under short-lived HMAC-SHA256 approval tokens.

---

## 2. System Topology

```text
Offline Curation & Build
  data/seed/*.csv
    │  scripts/import_catalog.py
    ├─► Schema, typed-FK, domain & provenance validation (+ rejected_rows report)
    ├─► Temp SQLite build (DELETE journal, PRAGMA foreign_keys=ON) -> integrity_check -> backup swap -> data/catalog.db
    ├─► Precomputed embeddings (FastEmbed BAAI/bge-small-en-v1.5, 384-dim) -> data/catalog_vectors.npz
    └─► SHA-256 checksums & diversity counts -> data/seed/catalog_manifest.json

Runtime Serving (Same-Origin Modular Monolith)
  Browser (React + Vite + TS, PDF.js Web Worker, tab state)
    │  /api/v1/* (JSON <= 64 KB, Host/Origin validated)
    ▼
  FastAPI (Python 3.12.9, Pydantic v2 extra="forbid", 1 worker)
    ├── Catalog Service (read-only sqlite3 ?mode=ro, TTL freshness computed on read)
    ├── Ranker Service (35/30/15/15/5 hybrid scoring, FastEmbed cosine or lexical fallback)
    ├── Draft Service (3-angle deterministic renderer, inline [n] citations, conservative diff)
    └── Capture Service (HMAC-SHA256 approval token, EmailMessage MIME builder -> .invalid)

Operator-Only Local Verification (Disconnected from HTTP Server)
  scripts/audit_contacts.py   Stage 0-3 domain & DNS/MX audit on private CSV -> aggregate stats
  scripts/find_emails.py      Founder email waterfall: own pages + DNS -> format -> SMTP RCPT (never DATA) -> tiers
  scripts/self_test.py        Takes captured .eml -> interactive terminal confirmation -> TLS SMTP / Mailpit
```

---

## 3. Canonical Data Model (`data/catalog.db`)

Five relational tables hold public reviewed startup intelligence (see [docs/architecture/data-model.md](docs/architecture/data-model.md) for DDL):

| Table | Key Columns | Integrity & Privacy Rules |
|---|---|---|
| `companies` | `id`, `name`, `canonical_domain` (UNIQUE), `city`, `india_presence_type`, `sector`, `stage` (nullable), `active_status`, `summary`, `selection_reason`, `skill_tags_json` | Distinct `india_presence_type` (`india_hq`, `india_team_and_hiring`, `india_r_and_d`); valid JSON array tags. |
| `founders` | `id`, `display_name` | **Zero email strings**, phone numbers, or inferred personal metadata. |
| `affiliations` | `id`, `founder_id` FK, `company_id` FK, `role`, `status`, `background_json` | `UNIQUE(founder_id, company_id, role)`; importer rejects duplicate `current` `(founder_id, company_id)` pairs. |
| `evidence` | `id`, `subject_type`, `subject_id`, `predicate`, `value_json`, `source_url`, `source_family`, `observed_at`, `published_at` (nullable), `expires_at` (nullable), `review_status`, `reuse_status` | Typed subject reference verified against `companies`, `founders`, `affiliations`, or `signals`; `published_at` never synthesized from `observed_at`. |
| `signals` | `id`, `company_id` FK, `evidence_id` FK, `kind`, `title`, `summary`, `role_tags_json`, `posted_at` (nullable), `expires_at` | `UNIQUE(company_id, evidence_id)`; funding/product events never mislabeled as active job vacancies. |

Sanitized contact metadata (source category, DNS status, contact tier, mailbox outcome, fixed-copy receipts, checked timestamp) is stored as reviewed `evidence` rows with `predicate = "contact_category"` and **no address strings**. Addresses, SMTP transcripts and the raw `contact_audit.csv` remain strictly outside version control (see [docs/architecture/email-engine.md](docs/architecture/email-engine.md)).

### Temporal Freshness (Computed at Read Time)

- Hiring / opportunity signals: `14` days recommended review window
- Founder affiliations: `90` days review window
- Contact attribution / DNS checks: `30` days review window
- Expired or revoked evidence rows (`review_status IN ('disputed', 'revoked')`) are excluded from positive ranking support and draft grounding.

---

## 4. Hybrid Ranking & Unknown-Aware Scoring

Eligibility gate before scoring:
- Company `active_status == "active"` and documented India operating presence.
- Affiliation `status == "current"`.
- No explicit hard preference contradiction against confirmed company attributes (if a preference is flagged hard and the company attribute is `null`/unknown, the record is kept with an explicit `hardUnknownFlags` warning rather than silently dropped or silently passed).

Weighted feature decomposition (sum of base weights = `100`):

| Feature | Base Weight | Scoring Rule (`f ∈ [0, 1]` or `null` unknown) |
|---|---|---|
| **Skills & role** | `35` | Canonicalized confirmed candidate skills intersecting sourced company/signal skill tags divided by reviewed relevant tag count; returns `null` if no comparable tags or no confirmed candidate skills exist. |
| **Project relevance** | `30` | Semantic mode: max over confirmed candidate projects of `clamp(cosine(project_vec, company_vec), 0.0, 1.0)` using `BAAI/bge-small-en-v1.5`. Lexical mode fallback: normalized token overlap (`rankMode = "lexical"`). Returns `null` if candidate supplies zero projects. |
| **Timing** | `15` | Fresh relevant open-role signal = `1.0`; fresh related non-matching role/product signal = `0.5`; explicitly evidenced closed/no-hiring status = `0.0`; absent signal = `null` (unknown). |
| **Preferences** | `15` | Split equally (`3.75` each) across four dimensions: `sector`, `role`, `location_or_remote`, `stage`. Only dimensions both stated by candidate and known on the company enter known weight `C`. Unstated or unknown company dimensions remain unknown (`3.75` stays out of `C`). |
| **Common ground** | `5` | Verified overlap on professional interests, domain activity, education, or past employer = `1.0`; explicitly verified non-overlap = `0.0`; otherwise `null`. Prestige/school brand is never weighted. |

Interval mathematics:
- Supported fit floor: `L = Σ (w_i * f_i)` over all known features `i`.
- Evidence coverage: `C = Σ w_i` over all known features `i` (`0 <= C <= 100`).
- Upper potential bound: `U = L + (100 - C)`.
- Deterministic sort key: `(-L, -C, affiliation_id)` using full IEEE-754 float precision (rounding to integer occurs only in display metadata). Non-finite (`NaN`, `Inf`) scores raise validation failures immediately. Contact availability never affects fit score.

---

## 5. Grounded Drafting & Safe Capture Pipeline

### 5.1 Three Outreach Angles
1. `builder_proof_of_work`: Leads with a concrete confirmed candidate project mapped to the startup's technical problem.
2. `product_insight`: Leads with an observed company signal/product focus paired with relevant candidate capability.
3. `direct_role_ask`: Concise ask anchored in a fresh hiring signal (or exploratory interest when no open role is verified).

Target length is `70–130` words, subject `<= 70` chars (rejecting misleading `RE:`/`FWD:` prefixes and CR/LF bytes), and one low-pressure call to action.

### 5.2 Conservative Edit Diff & Claim Meter
When a draft is generated, every factual clause is linked in `claimMap` to specific confirmed candidate fact IDs and reviewed catalog evidence IDs (`status = "source_supported"`). When the user edits the text and submits `POST /api/v1/drafts/review`, the backend performs deterministic sentence/clause comparison:
- Unchanged clauses retain `source_supported` (reverified against current non-revoked catalog evidence).
- Modified or newly authored factual sentences (especially containing metrics, organizations, roles, dates, or claims) are flagged `unresolved` until the user explicitly acknowledges them (`user_confirmed`) or removes them. `user_confirmed` is never mislabeled as `source_supported`.

### 5.3 HMAC-Signed Approval & Idempotent `.eml` Capture
1. `POST /api/v1/drafts/review` validates all evidence, verifies zero unresolved claims, canonicalizes `subject` and `body`, computes a SHA-256 `canonicalDigest` binding `{draftId, revision, profileVersion, affiliationId, catalogRelease, subject, body, claimManifest, fixedCaptureSink, issuedAt, expiresAt}`, and signs an HMAC-SHA256 `approvalToken` using a runtime-generated CSPRNG secret (`secrets.token_bytes(32)`).
2. `POST /api/v1/capture` rejects any payload containing recipient overrides (`recipient`, `to`, `cc`, `bcc`, `attachments`), validates token signature, TTL (`15` min default), `canonicalDigest`, and live `catalogRelease`, and builds an RFC 5322 message via `email.message.EmailMessage` addressed strictly to `capture-sink@example.invalid` from `noreply-draft@example.invalid`.
3. `captureId` and `Message-ID` derive deterministically from `canonicalDigest`, while MIME `Date` and `capturedAt` use the signed `issuedAt`, guaranteeing identical idempotent responses on duplicate clicks or retries without external side effects.

---

## 6. Security, Privacy & Reliability Boundaries

- **Same-Origin & CORS**: No wildcard `*` CORS. `POST` requests carrying an `Origin` header must match the configured origin allowlist.
- **Resource & Input Caps**: JSON request bodies capped at `64 KB`; candidate text snippets/projects bounded in length and count; client PDF processing capped at `5 MB` / `10` pages with worker timeout cancellation.
- **SQLite Safety**: Catalog is built into a temporary database with `DELETE` journal mode and `PRAGMA foreign_keys = ON`, verified via `PRAGMA integrity_check` and `sqlite3.Connection.backup()`, and atomically swapped. Runtime connections open `?mode=ro` with `PRAGMA foreign_keys = ON`.
- **Zero PII Logging**: Structured request logs emit only `request_id`, `method`, `path`, `status_code`, `latency_ms`, `catalog_release`, and `rank_mode`.

---

## 7. Architecture Decision Records

Detailed design trade-offs and rejected alternatives are documented in:
- [ADR 0001: Stateless API & Browser-Owned Workspace](docs/adr/0001-stateless-api-and-browser-owned-workspace.md)
- [ADR 0002: Read-Only SQLite Catalog & Rollback DELETE Journal](docs/adr/0002-sqlite-readonly-catalog-and-delete-journal.md)
- [ADR 0003: FastEmbed CPU Hybrid Ranking with Lexical Fallback](docs/adr/0003-fastembed-cpu-hybrid-ranking-with-lexical-fallback.md)
- [ADR 0004: HMAC-Signed MIME Capture & Isolated Self-Test CLI](docs/adr/0004-hmac-signed-mime-capture-and-isolated-self-test.md)
