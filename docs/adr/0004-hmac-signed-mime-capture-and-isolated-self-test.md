# ADR 0004: HMAC-Signed MIME Capture & Isolated Self-Test CLI

- **Status**: Accepted
- **Date**: 2026-12-05

## Context

Sending unsolicited cold emails to real founders from a public demo or unverified tool creates spam and reputational harm, while running a live SMTP daemon or Mailpit container adds operational complexity and arbitrary-recipient abuse risks.

## Decision

1. Render grounded drafts purely from approved candidate facts and reviewed catalog evidence across three selectable angles (`builder_proof_of_work`, `product_insight`, `direct_role_ask`).
2. Validate user edits via conservative sentence/clause diffing before issuing an HMAC-SHA256 approval token bound to a SHA-256 `canonicalDigest` (draft revision, profile version, catalog release, subject/body, claim manifest, issued timestamp, expiry, and fixed `.invalid` sink).
3. Construct RFC 5322 MIME payloads in process using Python `email.message.EmailMessage` addressed strictly to `capture-sink@example.invalid`, deriving `captureId` and `Message-ID` deterministically from `canonicalDigest` for idempotent replay.
4. Keep actual SMTP sending strictly inside an isolated, operator-only terminal utility (`scripts/self_test.py`) that requires explicit operator confirmation and delivers only to the operator's own configured mailbox or local Mailpit sink.

## Consequences

- **Positive**: Eliminates accidental founder sends and open-relay abuse from the public HTTP server, requires zero SMTP ports on hosted PaaS tiers, and still demonstrates real MIME construction plus repeatable own-inbox verification locally.
- **Negative**: Hosted visitors inspect downloadable `.eml` captures and MIME headers in the built-in drawer rather than triggering live mail transport.
