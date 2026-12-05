# Data Curation & Contact Audit Tracker

> **Privacy Notice**: Only aggregate metrics and sanitized contact categories (`published_named`, `published_shared`, `unresolved`, `invalid`) are published here. Raw audit spreadsheets reside solely in gitignored `data/private/`.

## 1. Curated Startup Corpus Summary

*Measured directly from `rel_20261205_e78b9a6f` (`scripts/import_catalog.py --build-vectors --strict`).*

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

## 2. Sanitized Contact Audit Pilot

*Executed via `uv run python scripts/audit_contacts.py --update-manifest` across all `54` active founder affiliations on `2026-12-05`.*

| Outcome Category | Count | Share (%) | Meaning |
|---|---|---|---|
| `A` — Published Named + Domain Valid | `2` | `3.7%` | Official public page links named work address to founder; syntax + DNS MX validated |
| `S` — Published Shared Route | `15` | `27.8%` | Official `careers@`, `founders@`, `humans@`, or `info@` company route |
| `U` — Unresolved | `37` | `68.5%` | Valid domain MX (`30/30` domains `valid_mx`), but no public email literal published on official pages (portal/contact forms only) |
| `I` — Invalid / Stale | `0` | `0.0%` | Invalid syntax, RFC 7505 null MX, or retired affiliation |
| **Total Attempted (`N = A+S+U+I`)** | **`54`** | **`100%`** | Minimum pilot floor `>= 15` exceeded |

---

## 3. Unit Economics & Cost-per-1,000 Waterfall

| Scenario | Formula Basis | Cash API Cost | Measured / Assumed Basis |
|---|---|---|---|
| Keyless Hybrid (Per 1,000 Attempts) | `1000 * (1.2 / 60) * 300 INR` | `INR 0` | Measured median time assumption `1.2 min/attempt` at assumed `INR 300/hr` -> `INR 6,000` labor |
| Keyless Hybrid (Per 1,000 Named Results at Measured `3.7%` Yield) | `27,000 * 6.00 INR` | `INR 0` | `ceil(1000 / (2/54)) = 27,000` attempts -> `INR 162,000` labor; demonstrates why keyless public web lookup alone is insufficient at scale |
| Hybrid + Shared Routes (`A + S = 17/54 = 31.5%`) | `ceil(1000 / 0.3148) * 6.00 INR` | `INR 0` | `3,177` attempts -> `INR 19,062` labor when shared team/careers routes are actionable |
| Tail-Enrichment Benchmark (Illustrative Only) | Local Stage 0–3 first + commercial lookup only on `U` (`685/1000`) | Plan dependent | Compare full subscription minimum + labor + verification against actual yielded named contacts before purchasing |
