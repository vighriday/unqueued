# ADR 0001: Stateless Public API & Browser-Owned Workspace

- **Status**: Accepted
- **Date**: 2026-12-05

## Context

Early career candidates test outreach tools by pasting or parsing CVs, iterating on matching preferences, and drafting personalized notes. Persisting candidate CVs, profile edits, draft revisions, and private test events on a public single-container demo server introduces unnecessary PII retention risk, requires authentication/session/CSRF tenancy isolation, and breaks cleanly on ephemeral hosting disks.

## Decision

1. Parse PDFs strictly in the browser inside a `PDF.js` Web Worker; never upload raw CV files to the backend.
2. Keep candidate profiles, ranked snapshots, draft revisions, approval receipts, and outreach timeline events inside browser tab state (in-memory by default, opt-in `sessionStorage` with explicit one-click reset).
3. Keep the FastAPI backend stateless with respect to user data: `/api/v1/matches`, `/api/v1/drafts`, `/api/v1/drafts/review`, and `/api/v1/capture` compute purely from validated request facts and the immutable read-only catalog.

## Consequences

- **Positive**: Zero server-side PII database, zero cross-tenant authorization surface, instant compatibility with ephemeral free hosting, and simplified horizontal scaling.
- **Negative**: Multi-device sync and server-side inbox webhooks require explicit future introduction of authenticated accounts and PostgreSQL persistence.
- **Mitigations**: Approval integrity across stateless requests is enforced cryptographically via HMAC-SHA256 signed digests (`ADR 0004`).
