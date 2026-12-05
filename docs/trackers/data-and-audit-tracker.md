# Data Curation & Contact Audit Tracker

> **Privacy Notice**: Only aggregate metrics and sanitized contact categories (`published_named`, `published_shared`, `unresolved`, `invalid`) are published here. Raw audit spreadsheets reside solely in gitignored `data/private/`.

## 1. Curated Startup Corpus Summary

*Status: `NOT YET POPULATED` — will be updated directly from `data/seed/catalog_manifest.json` after catalog import.*

| Metric | Target | Measured Value |
|---|---|---|
| Total Companies (`active`) | `25–30` (floor `15`) | `Pending` |
| Total Founder Affiliations (`current`) | `35–45` (floor `20`) | `Pending` |
| Distinct Indian Cities | `>= 3` | `Pending` |
| Non-Bengaluru Company Share | `>= 50%` | `Pending` |
| Distinct Discovery Source Families | `>= 2` | `Pending` |
| Non-YC Company Share | `>= 50%` | `Pending` |
| Reviewed Evidence Rows | `100%` admitted entities | `Pending` |
| Active Opportunity Signals | Verified current leads | `Pending` |

---

## 2. Sanitized Contact Audit Pilot

*Status: `NOT YET EXECUTED` — will be populated directly from `scripts/audit_contacts.py` summary output.*

| Outcome Category | Count | Share (%) | Meaning |
|---|---|---|---|
| `A` — Published Named + Domain Valid | `Pending` | `Pending` | Official source links work address to founder; domain passes syntax + MX/A check |
| `S` — Published Shared Route | `Pending` | `Pending` | Official team, careers, or generic `founders@` route |
| `U` — Unresolved | `Pending` | `Pending` | No published work route or temporary DNS lookup failure |
| `I` — Invalid / Stale | `Pending` | `Pending` | Invalid syntax, RFC 7505 null MX, or retired affiliation |
| **Total Attempted (`N = A+S+U+I`)** | `Pending` | `100%` | Minimum pilot floor `>= 15` |

---

## 3. Unit Economics & Cost-per-1,000 Waterfall

| Scenario | Formula Basis | Cash API Cost | Labor Assumption / Measured Basis |
|---|---|---|---|
| Keyless Hybrid (Measured Pilot) | `1000 * (t_med / 60) * 300 INR` | `INR 0` | Pending measured `t_med` from `audit_contacts.py` |
| Cost per 1,000 Named Results (`A > 0`) | `ceil(1000 / (A/N)) * per_attempt_cost` | `INR 0` | Pending measured yield `A / N` |
| Tail-Enrichment Benchmark (Illustrative) | Local Stage 0–3 first + commercial lookup only on `U` | Plan dependent | Reported separately with provider minimums once pilot yields are measured |
