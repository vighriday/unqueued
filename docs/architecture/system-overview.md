# System Overview

## 1. Runtime Boundaries

Unqueued separates offline data compilation, stateless online computation, browser-owned candidate state, and operator-only self-testing:

1. **Browser Client (`frontend/`)**
   - Parses candidate PDF resumes locally inside a `PDF.js` Web Worker (capped at `5 MB` and `10` pages, with timeout termination and manual-entry fallback).
   - Stores candidate profile facts, ranked snapshots, draft revisions, and outreach timeline events in tab-scoped memory (with optional opt-in `sessionStorage` and one-click reset).
   - Sends only confirmed minimal structured facts (never raw PDF bytes) to `/api/v1`.

2. **Same-Origin FastAPI Service (`backend/`)**
   - **`backend/api.py`**: HTTP routing, request size limiting (`<= 64 KB`), Origin validation on mutations, structured logging (`request_id`, latency, status), and global error formatting.
   - **`backend/catalog.py`**: Read-only SQLite access (`?mode=ro`, `PRAGMA foreign_keys = ON`), affiliation dossier assembly, computed TTL freshness evaluation (`14d` signals, `90d` affiliations, `30d` contact checks), and aggregate stats.
   - **`backend/embeddings.py`**: Lazy/startup quantized `BAAI/bge-small-en-v1.5` FastEmbed loader, offline catalog vector precomputation, bounded single-inference queue, and `NaN`/empty-vector rejection.
   - **`backend/ranker.py`**: Hybrid `35/30/15/15/5` scorer combining FastEmbed cosine relevance with canonical skill overlap, timing signals, preference splits, and common ground, preserving `unknown` vs `0` bounds (`L`, `U`, `C`).
   - **`backend/drafts.py`**: Grounded 3-angle template planner, inline `[n]` citation linker, and conservative sentence/clause edit diff (`source_supported`, `user_confirmed`, `unresolved`).
   - **`backend/capture.py`**: Evidence revalidation, SHA-256 canonical digest computation, startup-secret HMAC-SHA256 approval tokens, and deterministic RFC 5322 `EmailMessage` `.eml` generation addressed strictly to `example.invalid`.

3. **Offline & Operator CLI (`scripts/`)**
   - **`scripts/import_catalog.py`**: Validates `data/seed/*.csv`, outputs `data/rejected_rows.json`, compiles `data/catalog.db` atomically via `DELETE` journal + `PRAGMA integrity_check` + `sqlite3.Connection.backup()`, builds `data/catalog_vectors.npz`, and writes `data/seed/catalog_manifest.json`.
   - **`scripts/audit_contacts.py`**: Runs Stage 0–3 syntax & DNS/MX/null-MX/A checks on operator's local `data/private/contact_audit.csv`, emitting sanitized aggregate counts and privacy-safe `contact_category` evidence rows.
   - **`scripts/find_emails.py`** + **`scripts/email_engine/`**: Founder email waterfall (company pages with robots.txt obeyed, DMARC/SOA records, format inference, one SMTP `RCPT` session per mail domain with a catch-all probe and never `DATA`), writing full findings to gitignored `data/private/` and, with `--update-seed`, only sanitized tiers and receipts to `evidence.csv` and the manifest. See [email-engine.md](email-engine.md).
   - **`scripts/eval_rank.py`**: Evaluates semantic hybrid ranking against lexical fallback and exact-tag baseline across synthetic/consented profiles and benchmarks `N=100` / `N=1000` latency.
   - **`scripts/self_test.py`**: Standalone operator CLI that accepts a downloaded `.eml` capture, verifies body/recipient interactively, rewrites envelope/`From`/`To` to the operator's own mailbox, and delivers via authenticated TLS SMTP or local Mailpit.
   - **`scripts/run.py`**: Unified launcher that ensures catalog artifacts are present, optionally builds `frontend/`, and runs `uvicorn` (`1` worker) serving both `/api/v1` and static SPA assets.
   - **`scripts/check_repo_hygiene.py`**: Automated pre-commit & CI leak scanner blocking secrets, email addresses in public seeds, and non-public files.

---

## 2. Port Boundaries

Only external or swappable subsystems sit behind explicit protocol interfaces:

| Port | Purpose | Default Implementation | Fallback / Test Double |
|---|---|---|---|
| `EmbeddingProvider` | Encode project & company texts into unit-normalized 384-dim vectors | `FastEmbedProvider` (`BAAI/bge-small-en-v1.5`) | `LexicalOnlyProvider` (`rankMode="lexical"`) |
| `CatalogStore` | Read active companies, current affiliations, non-revoked evidence, and signals | `SQLiteCatalogStore` (`?mode=ro`) | In-memory SQLite test fixture |
| `DomainDnsChecker` | Perform bounded MX / null-MX / A fallback DNS checks in offline audit CLI | `DnspythonResolver` / `EmailValidatorChecker` | Deterministic mock DNS resolver in unit tests |
| `SmtpDeliveryTransport` | Deliver `.eml` to operator's own mailbox in standalone `scripts/self_test.py` | `TlsSmtpTransport` (stdlib `smtplib`) | `DryRunTransport` / local Mailpit |

No HTTP route ever instantiates `SmtpDeliveryTransport`.
