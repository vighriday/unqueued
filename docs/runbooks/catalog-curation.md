# Catalog Curation & Import Runbook

## 1. Admission Criteria

Every record in `data/seed/*.csv` must meet all five conditions:
1. **Documented India Presence**: Explicitly verified `india_hq`, `india_team_and_hiring`, or `india_r_and_d` from official company pages or primary portfolio disclosures.
2. **Active Entity**: Live official domain (`canonical_domain` normalized without `www.`) and verified operating status (`active`).
3. **Current Identifiable Founder**: First-party team/about page or authoritative directory listing a specific current founder (`status = current`).
4. **Early-Career Relevance**: Plausible technical, product, or founder-office entry point (`selection_reason` stated factually).
5. **Traceable Provenance**: Official `source_url`, a `source_family` that matches the URL host (`company_official` for the company domain or its ATS, `yc_directory` for YC, `vc_portfolio` for investor sites), `observed_at` UTC timestamp, nullable `published_at` (never guessed), and explicit `reuse_status`.
6. **Discovery Lead Recorded Separately**: If the company was found through a portfolio or directory, add one `discovery_listing` row on the company pointing at that listing (`portfolio_discovery_only`). A listing is a lead, not a source of company facts.

## 2. Diversity & Scale Targets

- Target: `25–30` companies and `35–45` current founder affiliations (hard minimum floor: `15` companies / `20` affiliations).
- Geographic diversity: Target `>= 50%` non-Bengaluru companies across at least `3` Indian cities.
- Source diversity: Target `>= 50%` non-YC companies across at least `2` discovery source families.
- Signal hygiene: Never label funding news (`funding_context`) or product launches (`product_launch`) as active hiring (`open_role`).

## 3. Running Validation & Build

```bash
# Dry-run validation + rejected rows diagnostics without overwriting catalog.db
uv run python scripts/import_catalog.py --check-only

# Full build: validates CSVs, writes data/catalog.db, precomputes FastEmbed vectors, updates manifest
uv run python scripts/import_catalog.py --build-vectors
```

Inspect `data/rejected_rows.json` if any row is flagged or rejected during curation. Compare against `data/examples/rejected_rows_report.sample.json` for schema conventions.
