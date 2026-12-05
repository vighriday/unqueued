# unqueued.

**Don't wait for the opening.** Career intelligence and evidence-backed startup outreach for early-career builders exploring startups in India.

Unqueued helps a candidate turn confirmed experience and projects into a ranked shortlist of Indian startup founders, inspect verified company context and dated hiring signals, draft concise evidence-cited cold emails, and safely capture RFC 5322 `.eml` test messages without ever sending mail to real founders from the public app.

---

## Core Guarantees

- **Zero Outbound Mail from the Public App**: `POST /api/v1/capture` binds an HMAC-SHA256 approval token to a fixed `example.invalid` sink and builds a real MIME `.eml` artifact in memory. Arbitrary recipient, `cc`, `bcc`, or attachment overrides are rejected at schema validation.
- **No Server-Side CV or Personal Workspace Persistence**: PDF parsing runs inside a client-side `PDF.js` Web Worker. Only confirmed minimal profile facts are sent per request to stateless `/api/v1` endpoints.
- **Evidence-First, Unknown-Aware Ranking**: Fits are scored across five transparent components (`35` Skills & role, `30` Project relevance, `15` Timing, `15` Preferences, `5` Common ground) returning explicit `[floor, upper]` bounds and evidence coverage rather than opaque single numbers or prestige proxies.
- **Hybrid Semantic + Lexical Parity**: Uses quantized CPU embeddings (`BAAI/bge-small-en-v1.5` via FastEmbed, 384-dim) with precomputed catalog vectors and exact dot-product cosine similarity, falling back cleanly to a documented lexical mode if model assets are unavailable.
- **Immutable Read-Only Catalog**: Curated CSVs compile offline into an integrity-checked SQLite database (`DELETE` journal mode, `PRAGMA foreign_keys = ON`) opened read-only (`?mode=ro`) at runtime. No founder email addresses exist in public catalog tables or API responses.

---

## Quick Start (Local)

### Prerequisites

- **Python**: `3.12.9` (pinned in `.python-version` and `pyproject.toml`)
- **Package manager**: [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`
- **Node.js**: `22.x` LTS (only required when building the `frontend/` SPA bundle)

### Setup & Launch

```bash
# 1. Create virtual environment and install locked Python dependencies
uv sync --dev

# 2. Validate seed CSVs, build data/catalog.db, and precompute catalog embeddings
uv run python scripts/import_catalog.py --build-vectors

# 3. Start the FastAPI server (and build/serve frontend SPA if present)
uv run python scripts/run.py
```

When running locally without `frontend/dist`, FastAPI exposes the full `/api/v1` JSON API and interactive OpenAPI docs at `http://127.0.0.1:8000/docs`. Once `frontend/` is built, `scripts/run.py` serves both the SPA and `/api/v1` on the same origin (`http://127.0.0.1:8000`).

### Verification & Tooling Commands

```bash
# Security, secret, PII, and repo hygiene check
uv run python scripts/check_repo_hygiene.py

# Full unit, invariant, contract, and end-to-end test suite
uv run pytest -v

# Catalog validation (schema, provenance, typed FKs, freshness, manifest)
uv run python scripts/import_catalog.py --check-only

# Evaluate hybrid semantic ranking vs lexical and exact-tag baselines
uv run python scripts/eval_rank.py

# Run operator-only contact DNS audit on private audit rows (requires private input CSV)
uv run python scripts/audit_contacts.py --help

# Operator-only local own-mailbox self-test CLI (explicit confirmation required)
uv run python scripts/self_test.py --help
```

---

## Architecture Overview

```text
Browser (React + Vite + TypeScript)
  ├─ Client PDF.js Web Worker (extracts text locally; raw PDF never leaves browser)
  └─ Tab-scoped memory / opt-in sessionStorage (profile, drafts, capture timeline)
         │  same-origin HTTPS/HTTP JSON (/api/v1)
         ▼
FastAPI Stateless API (Python 3.12, Pydantic v2 extra="forbid", 1 worker)
  ├─ /api/v1/health & /api/v1/catalog/stats   -> Catalog metadata & model readiness
  ├─ /api/v1/people/{id}                      -> Affiliation dossier, evidence & signals
  ├─ /api/v1/matches                          -> Hybrid FastEmbed + structured ranker
  ├─ /api/v1/drafts                           -> Grounded 3-angle planner & claim diff
  ├─ /api/v1/drafts/review                    -> Revalidation + HMAC approval token
  └─ /api/v1/capture                          -> Token verification + RFC 5322 .eml builder
         │  read-only SQLite (?mode=ro, PRAGMA foreign_keys=ON)
         ▼
Prebuilt SQLite Catalog + Precomputed 384-dim Catalog Vectors
```

See [DESIGN.md](DESIGN.md) for full architectural details and [docs/api/contract.md](docs/api/contract.md) for the complete HTTP schema.

---

## Repository Structure

```text
backend/                 Stateless FastAPI app, catalog reader, hybrid ranker, draft & capture engine
frontend/                React + Vite + TypeScript SPA, lazy Three.js globe, PDF.js worker, v1 client
data/
  seed/                  Curated 30-startup / 54-affiliation Indian seed CSVs + catalog_manifest.json
  examples/              Reference fixture schemas & sample validation rejection reports
docs/
  architecture/          System overview, data model, ranking & drafting specifications
  api/                   HTTP v1 integration contract and exported OpenAPI JSON
  adr/                   Architecture Decision Records (0001-0004)
  runbooks/              Catalog curation, contact audit methodology, deployment runbooks
  trackers/              Engineering release-readiness and sanitized catalog audit trackers
  eval/                  Ranking precision/nDCG and claim-grounding evaluation ledger
scripts/                 Runner, catalog importer, contact DNS auditor, rank evaluator, hygiene check, self-test CLI
tests/                   Unit, adversarial invariant, API contract, security, and end-to-end tests
```

---

## Documentation Index

- [DESIGN.md](DESIGN.md) — System design, scoring math, claim provenance, and security boundaries
- [CHANGELOG.md](CHANGELOG.md) — Versioned engineering and product history
- [SECURITY.md](SECURITY.md) — Threat model, safety controls, and disclosure policy
- [CONTRIBUTING.md](CONTRIBUTING.md) — Coding standards, data curation rules, and pre-PR checks
- [docs/README.md](docs/README.md) — Full architecture, ADR, API, runbook, eval, and tracker index

---

## License

Released under the [MIT License](LICENSE).
