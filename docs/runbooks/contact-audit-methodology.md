# Contact Discovery & Audit Methodology

## 1. Multi-Axis Contact Model

Unqueued separates three independent questions rather than collapsing them into an inflated "verified email" badge:
1. **Attribution** (`published_named` | `published_shared` | `unresolved` | `invalid`): Does a permitted official page explicitly publish a personal work address for this founder, or only a shared team/careers route (`founders@`, `careers@`, `hello@`)?
2. **Domain Mail Configuration** (`valid_mx` | `a_fallback` | `null_mx` | `invalid_syntax` | `timeout_unknown` | `not_checked`): Syntax via `email-validator` + bounded DNS `MX` / RFC 7505 `null MX` / `A` fallback check.
3. **Controlled Mailbox Verification** (`not_tested` | `controlled_test_only`): Reserved strictly for self-controlled test mailboxes; broad third-party SMTP `RCPT TO` probing is explicitly disabled due to catch-all ambiguity and rate limits.

## 2. Stage 0–4 Keyless Waterfall

- **Stage 0 (Identity)**: Confirm current founder, company, and official domain. Record misses immediately.
- **Stage 1 (Direct Official Inspection)**: Check official `/about`, `/team`, `/contact`, `/press`, `/careers` pages and publicly designated profiles for expressly published work routes.
- **Stage 2 (Domain Convention Corroboration)**: Observe organization email format *only* where published professional examples exist; record pattern presence as a research note without generating or exporting guessed personal addresses.
- **Stage 3 (Technical DNS Check)**: Run `scripts/audit_contacts.py` across `data/private/contact_audit.csv` with per-domain caching and timeouts.
- **Stage 4 (Controlled Verification)**: Demonstrate positive/negative/ambiguous verification strictly on operator-owned test domains (`scripts/self_test.py`).

## 3. Unit Economics & Cost-per-1,000 Formula

Let $N$ be total attempted founder affiliations, partitioned strictly as:
$$N = A + S + U + I$$
where:
- $A$: attributed published named + domain-valid results
- $S$: published shared routes (`careers@`, `founders@`, forms)
- $U$: unresolved (no published contact or DNS timeout)
- $I$: invalid (stale affiliation, null MX, or invalid syntax)

Keyless hybrid cost per 1,000 attempts:
$$\text{Attempt Cost}_{1000} = 1000 \times \frac{t_{\text{med}}}{60} \times r_{\text{labor}} + \text{cash}_{\text{API}}$$
Cost per **1,000 named attributed results** at measured yield $p = A / N$ (undefined / `N/A` if $A = 0$):
$$\text{Attempts Needed} = \lceil 1000 / p \rceil, \quad \text{Cost} = \text{Attempts Needed} \times \left(\frac{t_{\text{med}}}{60} \times r_{\text{labor}}\right)$$
Paid provider tail-enrichment benchmarks (e.g., running paid lookups solely on unresolved $U$ after keyless Stage 0–3 passes) are always reported separately with explicit plan minimums and assumptions.
