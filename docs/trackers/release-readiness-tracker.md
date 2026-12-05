# Release Readiness Tracker

Tracks implementation status and automated verification evidence across every core subsystem. Entries move to `VERIFIED` only after the corresponding command or test suite executes and passes on the current commit.

## Subsystem Implementation Status

| Subsystem | Module / Deliverable | Status | Verification Method |
|---|---|---|---|
| Repository Hygiene & CI | `.gitignore`, `.gitattributes`, `scripts/check_repo_hygiene.py`, `.github/workflows/ci.yml` | `VERIFIED` | `python scripts/check_repo_hygiene.py` |
| Python Toolchain & Manifests | `.python-version`, `pyproject.toml`, `uv.lock`, `requirements.txt`, `model_manifest.json` | `PENDING` | `uv sync --frozen --dev` |
| Curated Seed Catalog | `data/seed/*.csv`, `data/seed/catalog_manifest.json` | `PENDING` | `python scripts/import_catalog.py --check-only` |
| Read-Only Catalog Engine | `backend/catalog.py`, `scripts/import_catalog.py` | `PENDING` | `pytest tests/unit/test_catalog.py` |
| Hybrid Semantic & Lexical Ranker | `backend/embeddings.py`, `backend/ranker.py` | `PENDING` | `pytest tests/unit/test_ranker.py` |
| Grounded Draft & Claim Diff Engine | `backend/drafts.py` | `PENDING` | `pytest tests/unit/test_drafts.py` |
| HMAC Approval & `.eml` Capture | `backend/capture.py` | `PENDING` | `pytest tests/unit/test_capture.py` |
| FastAPI `/api/v1` & Security Guards | `backend/api.py`, `docs/api/openapi.json` | `PENDING` | `pytest tests/e2e/test_api_e2e.py` |
| Operator CLIs (`audit`, `eval`, `self_test`, `run`) | `scripts/{audit_contacts,eval_rank,self_test,run}.py` | `PENDING` | CLI smoke & unit checks |
| Frontend Integration & E2E Browser Flow | `frontend/` integration with `/api/v1` | `PENDING` | Deferred until `frontend/` is added & built |

---

## Core Invariant Matrix

| Invariant ID | Invariant Verified | Target Test Suite | Status |
|---|---|---|---|
| `INV-01` | Duplicate approval & logical intent concurrency safety (`40` concurrent requests -> `1` accepted) | `tests/unit/test_capture.py` | `PENDING` |
| `INV-02` | Stale draft revision / modified digest rejected with `409` or signature error | `tests/unit/test_capture.py` | `PENDING` |
| `INV-03` | Recipient / `cc` / `bcc` / attachment overrides rejected (`422` `extra="forbid"`) | `tests/e2e/test_api_safety.py` | `PENDING` |
| `INV-04` | Email header CR/LF injection rejected cleanly | `tests/unit/test_capture.py` | `PENDING` |
| `INV-05` | Deterministic idempotent capture replay (`captureId`, `Message-ID`, `Date`) | `tests/unit/test_capture.py` | `PENDING` |
| `INV-06` | `PRAGMA foreign_keys = ON` enforced per SQLite connection; runtime `?mode=ro` | `tests/unit/test_catalog.py` | `PENDING` |
| `INV-07` | Atomic catalog staging + `DELETE` journal + `integrity_check` + `backup()` | `tests/unit/test_catalog.py` | `PENDING` |
| `INV-08` | Unknown (`null`) vs explicit mismatch (`0.0`) interval math across `10,000` randomized cases | `tests/unit/test_ranker.py` | `PENDING` |
| `INV-09` | Non-finite (`NaN`/`Inf`) rejection in scoring & vector dot products | `tests/unit/test_ranker.py` | `PENDING` |
| `INV-10` | Prestige-neutral & contact-neutral ordering invariance | `tests/unit/test_ranker.py` | `PENDING` |
| `INV-11` | Conservative edit diff flags unsupported modified claims (`unresolved`) | `tests/unit/test_drafts.py` | `PENDING` |
| `INV-12` | Origin check on POST mutations, `<= 64 KB` JSON cap, PII-free logs | `tests/e2e/test_api_safety.py` | `PENDING` |
