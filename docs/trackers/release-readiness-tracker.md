# Release Readiness Tracker

Tracks implementation status and automated verification evidence across every core subsystem. Entries move to `VERIFIED` only after the corresponding command or test suite executes and passes on the current repository state.

## Subsystem Implementation Status

| Subsystem | Module / Deliverable | Status | Verification Method |
|---|---|---|---|
| Repository Hygiene & CI | `.gitignore`, `.gitattributes`, `scripts/check_repo_hygiene.py`, `.github/workflows/ci.yml` | `VERIFIED` | `uv run python scripts/check_repo_hygiene.py`; CI also runs `ruff check`, `ruff format --check`, `export_openapi.py --check` and `eval_rank.py --fail-on-regression` on every pull request |
| Python Toolchain & Manifests | `.python-version`, `pyproject.toml`, `uv.lock`, `requirements.txt`, `model_manifest.json` | `VERIFIED` | `uv sync --dev` (`Python 3.12.9`, `fastembed==0.9.1`) |
| Curated Seed Catalog | `data/seed/*.csv`, `data/seed/catalog_manifest.json` | `VERIFIED` | `uv run python scripts/import_catalog.py --build-vectors --strict` (`30` companies, `54` affiliations, `0` rejected) |
| Read-Only Catalog Engine | `backend/catalog.py`, `scripts/import_catalog.py` | `VERIFIED` | `uv run pytest tests/unit/test_catalog.py` (`35/35` passed, incl. source-family/host matrix, CRLF/LF release stability and contact tiers/receipts degrading instead of failing) |
| Hybrid Semantic & Lexical Ranker | `backend/embeddings.py`, `backend/ranker.py` | `VERIFIED` | `uv run pytest tests/unit/test_ranker.py` (`17/17` passed) + `tests/unit/test_eval_harness.py` (`7/7`) + `scripts/eval_rank.py --fail-on-regression` |
| Grounded Draft & Claim Diff Engine | `backend/drafts.py` | `VERIFIED` | `uv run pytest tests/unit/test_drafts.py` (`16/16` passed across `1,296` generated drafts: 54 founders × 3 angles × 8 profiles) |
| HMAC Approval & `.eml` Capture | `backend/capture.py` | `VERIFIED` | `uv run pytest tests/unit/test_capture.py` (`12/12` passed, incl. citation-free MIME body) |
| CLI, Edge Cases & Hygiene Guards | `scripts/*`, `tests/unit/test_cli_and_edge_cases.py` | `VERIFIED` | `uv run pytest tests/unit/test_cli_and_edge_cases.py` (`14/14` passed) |
| FastAPI `/api/v1` & Security Guards | `backend/api.py`, `docs/api/openapi.json` | `VERIFIED` | `uv run pytest tests/e2e/` (`22/22` passed, incl. SPA path containment and security headers) + cold-start `scripts/run.py --no-build` HTTP E2E probe |
| Operator CLIs (`audit`, `eval`, `self_test`, `run`) | `scripts/{audit_contacts,eval_rank,self_test,run}.py` | `VERIFIED` | `tests/unit/test_self_test_smtp.py` (`1/1` local SMTP sink delivery test), CLI audits & live HTTP capture flow |
| Founder Email Engine | `scripts/find_emails.py`, `scripts/email_engine/*`, `scripts/build_readme_graphics.py` | `VERIFIED` | `uv run pytest tests/unit/test_email_engine_*.py tests/unit/test_find_emails_cli.py tests/unit/test_build_readme_graphics.py` (`268/268` passed); measured run published as `rel_20261206_12849641` (25 of 54 founders confirmed or published, 32 SMTP sessions, 0 messages sent) |
| Frontend React + Vite + PDF.js SPA | `frontend/src/**`, `frontend/public/static-catalog.json` | `VERIFIED` | `npm test` (`64/64` Vitest/RTL tests), `npm run typecheck`, `npm run build`; Chromium end-to-end run (profile → PDF upload → Discover → draft → review → capture → tracker) and a 375 px sweep of all 12 routes with no horizontal overflow |

---

## Core Invariant Matrix

| Invariant ID | Invariant Verified | Target Test Suite | Status |
|---|---|---|---|
| `INV-01` | Duplicate approval & logical intent concurrency safety (`40` concurrent threads -> identical `captureId`) | `tests/unit/test_capture.py` | `VERIFIED` |
| `INV-02` | Stale draft revision / modified digest / server-restart secret rejected (`409`) | `tests/unit/test_capture.py` | `VERIFIED` |
| `INV-03` | Recipient / `cc` / `bcc` / attachment overrides rejected (`422` `extra="forbid"`) | `tests/unit/test_capture.py`, `tests/e2e/test_api_safety.py` | `VERIFIED` |
| `INV-04` | Email header CR/LF injection and `RE:`/`FWD:` prefixes rejected cleanly | `tests/unit/test_capture.py` | `VERIFIED` |
| `INV-05` | Deterministic idempotent capture replay (`captureId`, `Message-ID`, `Date`) | `tests/unit/test_capture.py`, `tests/e2e/test_api_e2e.py` | `VERIFIED` |
| `INV-06` | `PRAGMA foreign_keys = ON` enforced per SQLite connection; runtime `?mode=ro` | `tests/unit/test_catalog.py` | `VERIFIED` |
| `INV-07` | Atomic catalog staging + `DELETE` journal + `integrity_check` + `backup()` | `tests/unit/test_catalog.py` | `VERIFIED` |
| `INV-08` | Unknown (`null`) vs explicit mismatch (`0.0`) interval math across `10,000` randomized cases | `tests/unit/test_ranker.py` | `VERIFIED` |
| `INV-09` | Non-finite (`NaN`/`Inf`) rejection in scoring & vector dot products | `tests/unit/test_ranker.py` | `VERIFIED` |
| `INV-10` | Prestige-neutral & contact-neutral ordering invariance | `tests/unit/test_ranker.py` | `VERIFIED` |
| `INV-11` | Conservative edit diff flags unsupported modified claims (`unresolved`) and blocks revoked evidence (`409`) | `tests/unit/test_drafts.py` | `VERIFIED` |
| `INV-12` | Origin check on POST mutations (`403`), `<= 64 KB` JSON cap (`413`), PII-free logs | `tests/e2e/test_api_safety.py` | `VERIFIED` |
| `INV-13` | The mailbox check never issues `DATA` (no data call in the module source; a fake server sees no `DATA`) and never asks one MX about another domain's address | `tests/unit/test_email_engine_verify.py` | `VERIFIED` |
| `INV-14` | No address in public contact rows or manifest aggregates (`public_value` raises on `@`; the manifest guard writes nothing public) | `tests/unit/test_email_engine_tiers.py`, `tests/unit/test_find_emails_cli.py` | `VERIFIED` |
| `INV-15` | A catch-all server's acceptance never makes `verified`; a profile picture never makes `verified` | `tests/unit/test_email_engine_tiers.py` | `VERIFIED` |
