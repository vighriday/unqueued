# Contributing to Unqueued

Thank you for contributing to **Unqueued**. Please review the engineering and data-stewardship standards below before opening a pull request.

## Engineering Standards

- **Python**: Target Python `3.12.9` (pinned in `pyproject.toml` and `.python-version`). Keep functions small, strictly typed, and side-effect explicit.
- **Database Discipline**: Catalog CSVs are compiled offline via `scripts/import_catalog.py` into a read-only SQLite artifact (`DELETE` journal mode, `PRAGMA foreign_keys = ON`, atomic temp-build + verified backup swap). Runtime code opens the database read-only.
- **API Contracts**: Any change to `/api/v1` request/response models must regenerate `docs/api/openapi.json` (`python scripts/export_openapi.py`; CI runs `--check`) and preserve strict `extra="forbid"` validation.
- **No Unchecked Claims**: Never fabricate hiring signals, contact verification status, or benchmark figures. Distinguish `unknown` from explicit `0` mismatch everywhere.

## Data Curation Rules

1. **First-Party Verification**: Every company, founder affiliation, and opportunity signal must include an official `source_url`, `source_family`, `observed_at` UTC timestamp, and `reuse_status`.
2. **Terms & Respectful Access**: Never scrape behind logins, solve CAPTCHAs, or bypass `robots.txt`. Never collect commit-metadata emails or inferred personal addresses.
3. **No Public Emails**: `data/seed/*.csv` must never contain email addresses. Contact observation metadata (category, DNS outcome, timestamp) is sanitized before seed import.

## Pre-PR Checklist

```bash
python scripts/check_repo_hygiene.py
python scripts/import_catalog.py --check-only
python scripts/export_openapi.py --check
pytest -v
ruff check backend scripts tests
ruff format --check backend scripts tests
```
