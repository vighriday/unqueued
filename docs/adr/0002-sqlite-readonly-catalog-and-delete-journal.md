# ADR 0002: Read-Only SQLite Catalog & Rollback DELETE Journal

- **Status**: Accepted
- **Date**: 2026-12-05

## Context

The public service queries a curated catalog of Indian startups, founders, affiliations, reviewed evidence, and dated signals. SQLite versions prior to `3.51.3` (including `3.45.3` present on the reference Python `3.12.9` toolchain) carry a documented WAL-reset defect under specific crash/concurrent conditions, and read-only deployments on ephemeral filesystems require predictable single-file integrity.

## Decision

1. Compile `data/seed/*.csv` offline in `scripts/import_catalog.py` using stdlib `sqlite3` inside a single staging transaction with `PRAGMA journal_mode = DELETE` and `PRAGMA foreign_keys = ON`.
2. Run typed subject-ID verification, `PRAGMA integrity_check`, and `PRAGMA foreign_key_check`, then materialize `data/catalog.db` via `sqlite3.Connection.backup()`.
3. Open `data/catalog.db` at runtime via URI `?mode=ro` (`PRAGMA foreign_keys = ON`) inside a single FastAPI worker without SQLAlchemy or Alembic runtime overhead.

## Consequences

- **Positive**: Eliminates WAL sidecar file drift, prevents runtime mutation of catalog truth, avoids WAL-reset vulnerabilities on Python 3.12 SQLite runtimes, and keeps dependencies minimal.
- **Negative**: Catalog updates require re-running `scripts/import_catalog.py` (or redeploying the immutable build artifact). Future multi-user writable workspaces will migrate directly to PostgreSQL.
