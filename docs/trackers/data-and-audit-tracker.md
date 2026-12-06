# Data Curation & Contact Audit Tracker

> **Privacy Notice**: Only aggregate metrics, sanitized contact categories and contact tiers are published here. Addresses, candidates, SMTP transcripts and raw audit spreadsheets reside solely in gitignored `data/private/`.

## 1. Curated Startup Corpus Summary

*Measured directly from `rel_20261206_45a85d22` (`scripts/import_catalog.py --build-vectors --strict`).*

| Metric | Target | Measured Value |
|---|---|---|
| Total Companies (`active`) | `25–30` (floor `15`) | `30` |
| Total Founder Affiliations (`current`) | `35–45` (floor `20`) | `54` (`54` distinct founders) |
| Distinct Indian Cities | `>= 3` | `8` (`Bengaluru`, `Chennai`, `Mumbai`, `Noida`, `Hyderabad`, `Pune`, `New Delhi`, `Gurugram`) |
| Non-Bengaluru Company Share | `>= 50%` | `66.7%` (`20 / 30`) |
| Distinct Discovery Source Families | `>= 2` | `3` (`company_official`, `vc_portfolio`, `yc_directory`) |
| Non-YC Company Share | `>= 50%` | `83.3%` (`25 / 30`) |
| Reviewed Evidence Rows | `100%` admitted entities | `185` (`0` rejected rows; `158` company-official, `15` YC directory, `12` VC portfolio) |
| Verified Discovery Listings | Lead provenance recorded | `17` (Blume `4`, Peak XV `4`, Antler `3`, Z47 `1`, YC `5`); remaining `13` found via official company sources |
| Active Opportunity Signals | Verified current leads | `30` |

---

## 2. Founder Email Engine Results

*Measured by `uv run python scripts/find_emails.py --update-seed` across all `54` current founder affiliations on `2026-12-06` (`email_engine_summary` in `data/seed/catalog_manifest.json`). Method: [email engine notes](../architecture/email-engine.md).*

| Tier | Count | Share (%) | Meaning |
|---|---|---|---|
| `verified` | `18` | `33.3%` | The company's mail server (not catch-all) confirmed the mailbox exists |
| `published` | `7` | `13.0%` | The company or founder published the address; the server did not reject it |
| `likely` | `8` | `14.8%` | Unconfirmed; `6` match the company's own published format, `2` have a public profile picture registered to the address |
| `guess` | `20` | `37.0%` | Unconfirmed; a format borrowed from other catalog companies |
| `shared` | `1` | `1.9%` | Only a shared company inbox |
| `none` / `stale` | `0` | `0.0%` | |
| **Found (`verified + published`)** | **`25`** | **`46.3%`** | Pre-engine baseline (manual check of official pages, `2026-12-05`): `2 / 54` (`3.7%`) |

| Mailbox outcome (per founder row) | Count | Mail domains |
|---|---|---|
| `accepted` | `19` (`18` verified + `1` shared route) | |
| `catch_all` | `26` | `15` |
| `blocked` (`5.7.1` client-IP block from a home connection; all Microsoft-hosted) | `8` | `5` |
| `not_tested` (10-`RCPT` session cap reached) | `1` | |
| `rejected` | `0` | |

- **SMTP sessions:** `32` (30 company domains + 2 alternate mail domains), `0` messages sent. Providers by session: Google `26`, Microsoft `5`, Proofpoint `1`.
- **Format accuracy (leave-one-out, company's own addresses hidden):** first guess right for `6 / 8` known founder addresses, top 3 for `7 / 8`.
- **Calibration from the run's own sessions:** positive `accepted`, negative `rejected`, ambiguous `catch_all`.
- **Source categories** (`contact_audit_summary`): `published_named` `8`, `published_shared` `39`, `unresolved` `7`, `invalid` `0`; all `30` domains `valid_mx`.

---

## 3. Unit Economics & Cost-per-1,000

| Scenario | Formula | Paid API cost | Result |
|---|---|---|---|
| Research time per 1,000 founders | `35.39 min / 54 x 1,000 / 60 x INR 300/hr` | `INR 0` | `10.9 h` -> `INR 3,277` (time measured, rate assumed) |
| Engine machine time per 1,000 founders | `4.38 s (median) x 1,000` | `INR 0` | `73 min` |
| Per 1,000 founders researched, with a clean-IP host | `INR 3,277 + INR 0 + INR 500/month (assumed)` | `INR 0` | `INR 3,777` |
| Per 1,000 founders found (`25 / 54 = 46.3%`) | `INR 3,777 x 54 / 25` | `INR 0` | `2,160` founders researched -> `INR 8,158` |
| Pre-engine baseline at `2 / 54` (`3.7%`) | `ceil(1000 / (2 / 54))` | `INR 0` | `27,000` founders researched per 1,000 found |
