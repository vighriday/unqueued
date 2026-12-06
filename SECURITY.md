# Security Policy

## Threat Model & Safety Boundaries

Unqueued is engineered around strict privacy, non-fabrication, and zero-outbound-send guarantees:

1. **Capture-Only Public API**: The HTTP application has no SMTP client, no outbound mail credentials, and no arbitrary recipient handling. `POST /api/v1/capture` accepts only an HMAC-SHA256-signed approval token bound to a specific draft revision and fixed `.invalid` sink, rejecting any `recipient`, `cc`, `bcc`, `attachments`, or CR/LF header injection attempts.
2. **No Server-Side CV or Personal Workspace Storage**: PDF text extraction runs locally inside a browser Web Worker (`PDF.js`). Only user-confirmed minimal profile facts are sent per request to stateless matching and drafting endpoints; raw CVs are never uploaded or logged.
3. **Immutable Read-Only Catalog**: The backend opens the SQLite catalog in `?mode=ro` with `PRAGMA foreign_keys = ON`. Runtime requests cannot mutate catalog tables.
4. **No Private Contact Addresses in Public Data**: Public seed files and `/api/v1/people/{id}` responses expose only sanitized contact metadata (source category such as `published_named`, DNS status, contact tier, mailbox outcome, fixed-copy receipts and checked dates) — never email strings. The operator-only founder email engine keeps addresses and SMTP transcripts in gitignored `data/private/`, refuses to write any public value containing `@`, and its mailbox check sends `RCPT` only, never `DATA`.
5. **Request & Input Hardening**:
   - Strict Pydantic schemas (`extra="forbid"`), finite numeric checks, and bounded payload sizes (JSON <= 64 KB).
   - Same-origin posture with explicit `Origin` checks on `POST` mutations and zero wildcard CORS.
   - Safe URL scheme allowlisting (`https://` / `http://`) for external references, `noopener noreferrer` links, and CSV formula-prefix escaping on client exports.
   - Structured logs emit only `request_id`, `operation`, `latency_ms`, `status_code`, `catalog_release`, and counts — never candidate facts, draft text, or addresses.

6. **Static Serving & Browser Hardening**:
   - The SPA fallback resolves files strictly inside the built `frontend/dist` directory; handler configuration is bound at startup, never through request parameters.
   - Every response carries `Content-Security-Policy` (same-origin scripts, no `eval`, `frame-ancestors 'none'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Opener-Policy`, and a restrictive `Permissions-Policy`. API responses are `Cache-Control: no-store`.
7. **Claim Integrity**: Review never trusts client-supplied claim status. Source support is re-derived from the deterministic renderer and live catalog evidence, and the approval digest binds the evaluated claim manifest and approval window.

### Known Limitations

- POST `Origin` checks accept the request's own `Host`, so DNS-rebinding against a loopback instance is not blocked. The API holds no secrets or user state, which bounds the impact; set `UNQUEUED_ALLOWED_ORIGINS` and bind to loopback for local use.
- `sessionStorage` is not an encrypted vault. Personal-profile persistence is opt-in and cleared by workspace reset.

## Supported Versions

Only the current `main` branch and tagged `0.x` releases receive security updates.

## Reporting a Vulnerability

Do not open a public GitHub issue for security vulnerabilities. Please report issues privately to the repository maintainer via GitHub Security Advisories or direct maintainer email.
