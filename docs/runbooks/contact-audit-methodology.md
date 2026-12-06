# Contact Discovery & Audit Methodology

## 1. Multi-Axis Contact Model

Unqueued separates four questions rather than collapsing them into an inflated "verified email" badge:
1. **Attribution** (`published_named` | `published_shared` | `unresolved` | `invalid`): Does a permitted official source publish a personal work address for this founder, or only a shared team/careers route (`founders@`, `careers@`, `hello@`)?
2. **Domain Mail Configuration** (`valid_mx` | `a_fallback` | `null_mx` | `invalid_syntax` | `timeout_unknown` | `not_checked`): Syntax via `email-validator` + bounded DNS `MX` / RFC 7505 `null MX` / `A` fallback check.
3. **Mailbox Check** (`accepted` | `rejected` | `catch_all` | `blocked` | `not_tested`): One SMTP session per mail domain asks `RCPT TO` only (random catch-all probe first, at most 10 `RCPT`, `MAIL FROM:<>`, never `DATA`). A catch-all server's "yes" confirms nothing; a policy block or timeout is `blocked`, never `accepted`.
4. **Contact Tier** (`verified` | `published` | `likely` | `guess` | `shared` | `none` | `stale`): How sure the engine is about the founder's best address, with fixed-copy receipts for every step that supports it.

## 2. Stage 0–4 Keyless Waterfall

Run by `scripts/find_emails.py`; full rules, measured results and limits in [email-engine.md](../architecture/email-engine.md).

- **Stage 0 (Identity & MX)**: Confirm current founder, company and official domain; look up the domain's MX records.
- **Stage 1 (Published Sources)**: Up to 12 fixed official paths per domain with robots.txt obeyed (Cloudflare-encoded addresses decoded, grievance officer contacts tagged), DMARC `rua`/`ruf` and SOA `RNAME` records, alternate mail domains seen on the company's own pages, and researcher notes that cite a public `source_url`.
- **Stage 2 (Format Inference)**: Learn the company's address format only from addresses it published; otherwise fall back to formats common at other catalog companies, labelled as such. Leave-one-out accuracy is measured on every known address.
- **Stage 3 (Mailbox Check)**: SMTP `RCPT` as above, at least 3 s between sessions. A profile-picture lookup (Gravatar) corroborates an unconfirmable top candidate but never confirms it.
- **Stage 4 (Tiers & Receipts)**: Assign one tier per affiliation; publish only `category`, `dns_status`, `tier`, `mailbox` and receipts. Any public value containing `@` is refused; addresses stay in gitignored `data/private/`.

Real sends are never part of the waterfall: `scripts/self_test.py` delivers a captured `.eml` only to the operator's own mailbox.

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

With the engine, the yield is $p = (\text{verified} + \text{published}) / N = 25 / 54$; the measured inputs and the worked cost per 1,000 founders are in [email-engine.md](../architecture/email-engine.md#5-cost-per-1000-founders).
