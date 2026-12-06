# Canonical Data Model & Catalog Provenance

## 1. Five-Table SQLite Schema

The compiled SQLite database (`data/catalog.db`) contains five normalized catalog tables constructed from matching CSV files in `data/seed/`:

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = DELETE;

CREATE TABLE companies (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    canonical_domain TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL,
    india_presence_type TEXT NOT NULL CHECK (
        india_presence_type IN ('india_hq', 'india_team_and_hiring', 'india_r_and_d')
    ),
    sector TEXT NOT NULL,
    stage TEXT,
    active_status TEXT NOT NULL CHECK (active_status IN ('active', 'inactive', 'acquired')),
    summary TEXT NOT NULL,
    selection_reason TEXT NOT NULL,
    skill_tags_json TEXT NOT NULL
);

CREATE TABLE founders (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE affiliations (
    id TEXT PRIMARY KEY,
    founder_id TEXT NOT NULL REFERENCES founders(id) ON DELETE RESTRICT,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    role TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('current', 'former', 'disputed')),
    background_json TEXT NOT NULL,
    UNIQUE(founder_id, company_id, role)
);

CREATE TABLE evidence (
    id TEXT PRIMARY KEY,
    subject_type TEXT NOT NULL CHECK (
        subject_type IN ('company', 'founder', 'affiliation', 'signal')
    ),
    subject_id TEXT NOT NULL,
    predicate TEXT NOT NULL,
    value_json TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_family TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    published_at TEXT,
    expires_at TEXT,
    review_status TEXT NOT NULL CHECK (
        review_status IN ('reviewed', 'pending', 'disputed', 'revoked')
    ),
    reuse_status TEXT NOT NULL CHECK (
        reuse_status IN ('official_public_paraphrase', 'portfolio_discovery_only', 'open_license', 'restricted')
    )
);

CREATE TABLE signals (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    evidence_id TEXT NOT NULL REFERENCES evidence(id) ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK (
        kind IN ('open_role', 'hiring_signal', 'product_launch', 'funding_context', 'no_open_roles')
    ),
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    role_tags_json TEXT NOT NULL,
    posted_at TEXT,
    expires_at TEXT NOT NULL,
    UNIQUE(company_id, evidence_id)
);

CREATE INDEX idx_affiliations_company_status ON affiliations(company_id, status);
CREATE INDEX idx_evidence_subject_review ON evidence(subject_type, subject_id, review_status);
CREATE INDEX idx_signals_company_expires ON signals(company_id, expires_at);
```

---

## 2. Import & Integrity Guarantees

`scripts/import_catalog.py` enforces the following invariants before replacing `data/catalog.db`:

1. **JSON & Schema Checks**: Every JSON column (`skill_tags_json`, `background_json`, `value_json`, `role_tags_json`) must parse cleanly; string arrays must contain trimmed non-empty strings.
2. **Typed Reference Verification**: Every `evidence.subject_id` is verified to exist in the exact table denoted by `subject_type` (`company` -> `companies`, `founder` -> `founders`, `affiliation` -> `affiliations`, `signal` -> `signals`, checked after signal load or in two-pass validation).
3. **No Duplicate Current Affiliations**: A founder and company may have historical roles, but the importer rejects duplicate `current` rows for the same `(founder_id, company_id)` pair.
4. **URL & Privacy Sanitization**: Every `source_url` must use `https://` or `http://`. Zero email addresses are permitted anywhere in `data/seed/*.csv` (rejected immediately).
5. **Temporal Integrity**: `observed_at` must be ISO-8601 UTC. Nullable `published_at` and `posted_at` stay `NULL` when upstream dates are unknown — never synthesized from `observed_at`.
6. **Atomic Build & Backup Verification**: Records compile inside a single transaction in a staging database (`PRAGMA journal_mode = DELETE`, `PRAGMA foreign_keys = ON`), pass `PRAGMA integrity_check` and `PRAGMA foreign_key_check`, and are copied into `data/catalog.db` via `sqlite3.Connection.backup()`. Rejected rows emit to a structured rejection report without leaving partial state.

---

### Source Families & Discovery Provenance

`source_family` always describes the host of `source_url`, never how a company was found:

| Family | Allowed hosts |
|---|---|
| `company_official` | The company's canonical domain or a subdomain, or a company-designated ATS (`jobs.ashbyhq.com`, `jobs.lever.co`, Greenhouse boards) |
| `yc_directory` | `ycombinator.com` |
| `vc_portfolio` | Recognised investor portfolio hosts (e.g. `blume.vc`, `peakxv.com`, `antler.co`, `z47.com`) |

How a company entered the catalog is recorded separately as a `discovery_listing` evidence row on the company (portfolio or directory URL, `investor` in `value_json`, `reuse_status = portfolio_discovery_only`). The importer rejects family/host mismatches (`SOURCE_FAMILY_MISMATCH`) and discovery rows that cite official sites or target non-company subjects.

Release IDs are content-addressed: `rel_<newest observed_at date>_<hash of LF-normalised CSVs>`, so identical data yields the same release on any OS or build day.

## 3. Sanitized Contact Metadata vs Private Audit Data

The founder email engine (`scripts/find_emails.py`, described in [email-engine.md](email-engine.md)) and the private audit (`data/private/contact_audit.csv`, gitignored) hold the full research: addresses, candidates, SMTP transcripts, minutes spent and failure reasons. Public catalog `evidence` rows with `predicate = "contact_category"` (one per affiliation, `subject_type = "affiliation"`) expose **only** this shape:

```json
{
  "category": "published_shared",
  "dns_status": "valid_mx",
  "checked_at": "2026-12-06T13:42:43Z",
  "method": "engine_v1",
  "tier": "likely",
  "mailbox": "catch_all",
  "receipts": [
    { "kind": "format_evidence", "label": "Address format learned from 1 other address(es) at this company", "observedAt": "2026-12-06T13:42:43Z" },
    { "kind": "catch_all", "label": "This server accepts every address, so the mailbox can't be confirmed", "observedAt": "2026-12-06T13:42:43Z" }
  ]
}
```

| Field | Allowed values | Meaning |
|:--|:--|:--|
| `category` | `published_named`, `published_shared`, `unresolved`, `invalid` | Where an address came from: the company or founder published one for this founder, only a shared route, nothing, or a broken domain |
| `dns_status` | `valid_mx`, `a_fallback`, `null_mx`, `invalid_syntax`, `timeout_unknown`, `not_checked` | Whether the company's domain accepts mail at all |
| `tier` | `verified`, `published`, `likely`, `guess`, `shared`, `none`, `stale` | How sure the engine is about the founder's best address |
| `mailbox` | `accepted`, `rejected`, `catch_all`, `blocked`, `not_tested` | What the company's mail server said about that address |
| `receipts[].kind` | `site_page`, `grievance_officer`, `dmarc`, `soa`, `researcher_note`, `format_evidence`, `format_prior`, `mailbox_accepted`, `mailbox_rejected`, `catch_all`, `blocked`, `avatar`, `mail_domain` | One proof point each, with a fixed-copy `label` and `observedAt` |

`tier`, `mailbox` and `receipts` are optional: rows written before the engine carry only the first four fields, and the API reports them as `null`/empty. The row's `expires_at` is `checked_at` + 30 days.

`catalog_manifest.json` carries two aggregates: `contact_audit_summary` (counts by `category`) and `email_engine_summary` (tiers, waterfall stages, mailbox outcomes, mail providers, leave-one-out accuracy, calibration, timing, SMTP sessions, cash spent and the pre-engine baseline). The API serves them as `contactAuditSummary` and `emailEngine`; dossiers expose the row as `contact`, and match and company rows expose the tier as `contactTier`.

No email local part, address string or contact-identifying raw excerpt ever enters `data/seed/*.csv`, the manifest or an HTTP response: the importer rejects any email in a seed CSV, the engine's `public_value()` refuses any string containing `@`, and `scripts/check_repo_hygiene.py` fails CI on an address at any catalog domain.

---

## 4. Browser-Owned Workspace State

No candidate or outreach tables exist in SQLite. The browser manages:
- `profile`: `{ id, version, confirmedFacts[], preferences }`
- `matches`: `{ catalogRelease, profileVersion, rankVersion, mode, results[] }`
- `draft`: `{ id, revision, subject, body, claimMap, profileVersion, catalogRelease, affiliationId }`
- `approval`: `{ approvalToken, canonicalDigest, expiresAt, fixedCaptureSink }`
- `events`: `[{ captureId, draftId, revision, state, capturedAt, mime, intendedAffiliationId, note }]`
