# HTTP API v1 Contract (`/api/v1`)

This contract defines the exact interface between the `frontend/` SPA and the stateless FastAPI backend. Machine-readable OpenAPI JSON is exported at [docs/api/openapi.json](openapi.json).

## Global Conventions

- **Base Path**: `/api/v1` (same origin as the built SPA).
- **Content-Type**: `application/json; charset=utf-8`
- **Payload Cap**: Maximum JSON request body size is `65536` bytes (`64 KB`); exceeding this returns HTTP `413`.
- **Strict Validation**: Every request body uses `extra="forbid"`. Unknown fields trigger HTTP `422`.
- **Origin Protection**: `POST` requests supplying an `Origin` header must match the configured allowlist; unexpected origins receive HTTP `403`.
- **Error Envelope**:
  ```json
  {
    "code": "STRING_ERROR_CODE",
    "message": "Human-readable explanation",
    "requestId": "req_01J...",
    "fieldErrors": [
      { "field": "body.subject", "message": "Must not contain newlines" }
    ]
  }
  ```
- **HTTP Status Codes**:
  - `400` Malformed JSON or header/protocol error
  - `403` Disallowed `Origin` header on mutation
  - `404` Unknown `affiliationId`
  - `409` Stale `catalogRelease` or digest/revision conflict
  - `413` Request payload > 64 KB
  - `422` Schema validation error, non-finite number, or unresolved edited claims
  - `429` Inference concurrency capacity limit exceeded
  - `503` Catalog database unavailable or corrupted

---

## 1. `GET /api/v1/health`

Returns runtime readiness, active catalog release, and model state. Contains zero secrets.

**Response `200`**:
```json
{
  "ready": true,
  "catalogRelease": "rel_20261206_12849641",
  "semanticReady": true,
  "rankMode": "hybrid_semantic",
  "modelVersion": "BAAI/bge-small-en-v1.5@fastembed-onnx",
  "affiliationCount": 54,
  "companyCount": 30
}
```
(`rankMode` is `"hybrid_semantic"` when FastEmbed + precomputed vectors are active, or `"lexical"` in fallback mode.) `HEAD /api/v1/health` also returns `200`, with no body, for uptime monitors.

---

## 2. `GET /api/v1/catalog/stats`

Returns curated corpus distributions, freshness counts, sanitized aggregate contact pilot metrics, and transparent unit-economics assumptions.

**Response `200`**:
```json
{
  "catalogRelease": "rel_20261206_12849641",
  "generatedAt": "2026-12-06T15:56:28Z",
  "counts": {
    "companies": 30,
    "founders": 54,
    "affiliations": 54,
    "reviewedEvidence": 185,
    "signals": 30
  },
  "sourceFamilies": {
    "company_official": 158,
    "vc_portfolio": 12,
    "yc_directory": 15
  },
  "cities": {
    "Bengaluru": 10,
    "Chennai": 6,
    "Mumbai": 4,
    "Noida": 3,
    "Hyderabad": 2,
    "New Delhi": 2,
    "Pune": 2,
    "Gurugram": 1
  },
  "sectors": {
    "AI / Developer Tools": 3,
    "Voice & Speech AI": 3,
    "...": 1
  },
  "diversityMetrics": {
    "nonBengaluruCompanyShare": 0.667,
    "nonYcCompanyShare": 0.833,
    "distinctCities": 8,
    "distinctSourceFamilies": 3
  },
  "contactAuditSummary": {
    "isMeasured": true,
    "attempted": 54,
    "publishedNamed": 8,
    "publishedShared": 39,
    "unresolved": 7,
    "invalid": 0,
    "dnsValidAmongNamed": 8,
    "medianMinutesPerAttempt": 0.46
  },
  "emailEngine": {
    "isMeasured": true,
    "attempted": 54,
    "tiers": { "verified": 18, "published": 7, "likely": 8, "guess": 20, "shared": 1, "none": 0, "stale": 0 },
    "found": 25,
    "waterfall": [
      { "stage": "published_site", "label": "Published on the company's website", "resolved": 4 },
      { "stage": "...", "label": "...", "resolved": 0 }
    ],
    "mailbox": { "accepted": 19, "rejected": 0, "catchAll": 26, "blocked": 8, "notTested": 1 },
    "providers": { "google": 26, "microsoft": 5, "proofpoint": 1 },
    "catchAllDomains": 15,
    "blockedDomains": 5,
    "accuracy": { "n": 8, "top1": 6, "top3": 7, "founderN": 8, "founderTop1": 6 },
    "accuracyWithColleagues": { "n": 8, "top1": 6, "top3": 7, "founderN": 8, "founderTop1": 6 },
    "calibration": { "positive": "accepted", "negative": "rejected", "ambiguous": "catch_all" },
    "medianAutomatedSeconds": 4.38,
    "manualMinutesTotal": 35.39,
    "smtpSessions": 32,
    "cashInr": 0,
    "baseline": { "found": 2, "attempted": 54, "method": "manual check of official pages", "date": "2026-12-05" }
  },
  "costEstimates": {
    "isAssumption": true,
    "currency": "INR",
    "assumedHourlyRateInr": 300,
    "keylessHybridPer1kAttemptsInr": 3277,
    "notes": "Measured 0.66 min of research per founder at an assumed INR 300/hr; INR 0 paid APIs. A clean-IP server for blocked mail domains (about INR 500/month, assumed) is extra."
  }
}
```
`contactAuditSummary` counts founders by where their address came from (`publishedNamed`: the company or founder published one). `emailEngine` is the founder email engine's measured run (aggregates only, never an address); it is `null` for a catalog built without one. Field meanings: [email engine notes](../architecture/email-engine.md).

---

## 2b. `GET /api/v1/catalog/companies`

Company-level view of the active catalog used by the hub map and catalog browser.

**Response `200`** (abridged):
```json
{
  "catalogRelease": "rel_20261206_12849641",
  "companies": [
    {
      "id": "cmp_acme",
      "name": "Acme Ledger",
      "canonicalDomain": "acme.example",
      "city": "Hyderabad",
      "hub": "Hyderabad",
      "sector": "Fintech / FinOps",
      "stage": "Series A",
      "indiaPresenceType": "india_hq",
      "summary": "AI-native finance operations and automated business observability SaaS platform.",
      "skillTags": ["python", "sql", "fastapi", "distributed-systems", "finops"],
      "founders": [
        { "affiliationId": "aff_acme_asha_rao", "displayName": "Asha Rao", "role": "Co-Founder & CTO", "contactCategory": "published_shared", "contactTier": "verified" }
      ],
      "primarySignal": { "id": "sig_acme_1", "kind": "open_role", "title": "Engineering & Product Open Roles", "isStale": false, "...": "..." },
      "discovery": [
        { "sourceFamily": "vc_portfolio", "investor": "Example Ventures", "sourceUrl": "https://vc.example/portfolio/acme", "observedAt": "2026-12-05T21:30:00Z" }
      ],
      "sourceFamilies": ["company_official", "vc_portfolio"]
    }
  ]
}
```
`hub` groups New Delhi, Gurugram and Noida as `Delhi NCR`. `primarySignal` is the freshest signal by priority (`open_role` > `hiring_signal` > `product_launch` > `funding_context`).

---

## 3. `GET /api/v1/people/{affiliationId}`

Returns the full dossier for an `affiliationId` (`aff_...`), including company context, founder background, reviewed evidence links, dated signals, and the sanitized contact: its source category, tier, mailbox outcome and receipts (never an email address).

**Response `200`**:
```json
{
  "affiliationId": "aff_acme_asha_rao",
  "founderId": "fnd_asha_rao",
  "displayName": "Asha Rao",
  "role": "Co-Founder & CTO",
  "status": "current",
  "background": {
    "summary": "Engineering leader focused on automated finance data pipelines and ledger reconciliation.",
    "pastEmployers": ["..."],
    "institutions": ["..."],
    "interests": ["fintech", "data engineering", "ai workflows"]
  },
  "company": {
    "id": "cmp_acme",
    "name": "Acme Ledger",
    "canonicalDomain": "acme.example",
    "city": "Hyderabad",
    "indiaPresenceType": "india_hq",
    "sector": "Fintech / FinOps",
    "stage": "Series A",
    "activeStatus": "active",
    "summary": "Finance operations observability and automated reconciliation platform.",
    "selectionReason": "High-throughput financial pipeline engineering outside Bengaluru.",
    "skillTags": ["python", "sql", "fastapi", "distributed-systems"]
  },
  "contact": {
    "category": "published_shared",
    "dnsStatus": "valid_mx",
    "checkedAt": "2026-12-06T13:42:43Z",
    "isStale": false,
    "guidance": "The company's mail server confirmed this mailbox exists. The address is kept private; test emails go to a capture sink.",
    "tier": "verified",
    "mailbox": "accepted",
    "receipts": [
      { "kind": "format_evidence", "label": "Address format learned from 2 other address(es) at this company", "observedAt": "2026-12-06T13:42:43Z" },
      { "kind": "mailbox_accepted", "label": "The company's mail server confirmed this mailbox exists", "observedAt": "2026-12-06T13:42:43Z" }
    ]
  },
  "evidence": [
    {
      "id": "ev_acme_about",
      "predicate": "founder_role",
      "summary": "Listed as Co-Founder & CTO on official Acme Ledger leadership page.",
      "sourceUrl": "https://acme.example/about",
      "sourceFamily": "company_official",
      "observedAt": "2026-12-05T16:10:00Z",
      "publishedAt": null,
      "expiresAt": "2027-03-05T16:10:00Z",
      "isStale": false,
      "reviewStatus": "reviewed",
      "reuseStatus": "official_public_paraphrase"
    }
  ],
  "signals": [
    {
      "id": "sig_acme_eng",
      "kind": "open_role",
      "title": "Backend / Platform Engineering",
      "summary": "Active technical openings on Acme Ledger's official ATS board.",
      "roleTags": ["backend", "python", "sql"],
      "postedAt": null,
      "observedAt": "2026-12-05T16:10:00Z",
      "expiresAt": "2026-12-19T16:10:00Z",
      "isStale": false,
      "evidenceId": "ev_acme_jobs"
    }
  ]
}
```

`contact.tier` is one of `verified`, `published`, `likely`, `guess`, `shared`, `none`, `stale`; `contact.mailbox` is `accepted`, `rejected`, `catch_all`, `blocked` or `not_tested`; each receipt has a fixed `kind`, fixed-copy `label` and `observedAt`. All three are `null`/empty for a contact row written before the email engine. `guidance` follows the tier when one is present. Match results and company founder rows carry the same tier as `contactTier`. See the [email engine notes](../architecture/email-engine.md) for how each value is decided.

---

## 4. `POST /api/v1/matches`

Ranks current Indian startup affiliations against confirmed candidate profile facts and preferences.

**Request**:
```json
{
  "profileVersion": 1,
  "confirmedFacts": {
    "skills": ["Python", "FastAPI", "SQL", "React"],
    "projects": [
      {
        "id": "prj_1",
        "title": "Semantic Document Search Service",
        "summary": "Built a FastAPI + SQLite retrieval service indexing technical PDFs with sub-50ms search."
      }
    ],
    "institutions": ["NIT Trichy"],
    "pastEmployers": [],
    "interests": ["fintech", "developer tools"],
    "targetRoles": ["Backend Engineer", "Founding Engineer"]
  },
  "preferences": {
    "sector": { "value": "Fintech / FinOps", "hard": false },
    "role": { "value": "Backend Engineer", "hard": false },
    "locationOrRemote": { "value": "Hyderabad", "hard": false },
    "stage": { "value": "Seed", "hard": false }
  },
  "filters": {
    "city": null,
    "sector": null,
    "nonBengaluruOnly": false,
    "nonYcOnly": false,
    "limit": 10
  }
}
```

**Response `200`**:
```json
{
  "rankVersion": "hybrid-v1",
  "mode": "hybrid_semantic",
  "modeReason": null,
  "catalogRelease": "rel_20261206_12849641",
  "totalEligible": 28,
  "results": [
    {
      "affiliationId": "aff_acme_asha_rao",
      "founderName": "Asha Rao",
      "founderRole": "Co-Founder & CTO",
      "companyId": "cmp_acme",
      "companyName": "Acme Ledger",
      "city": "Hyderabad",
      "sector": "Fintech / FinOps",
      "stage": "Series A",
      "indiaPresenceType": "india_hq",
      "floor": 68.5,
      "upper": 73.5,
      "coverage": 95.0,
      "displayFloor": 69,
      "displayUpper": 74,
      "features": {
        "skillsAndRole": { "weight": 35.0, "score": 0.8, "known": true },
        "projectRelevance": { "weight": 30.0, "score": 0.6, "known": true },
        "timing": { "weight": 15.0, "score": 1.0, "known": true },
        "preferences": { "weight": 15.0, "score": 0.5, "known": true, "knownWeight": 15.0 },
        "commonGround": { "weight": 5.0, "score": null, "known": false }
      },
      "reasons": [
        "3/4 core technical tags matched (python, fastapi, sql).",
        "Semantic project overlap with finance pipeline engineering."
      ],
      "whyNow": "Relevant open roles: Backend / Platform Engineering · observed 2026-12-05.",
      "commonGround": [],
      "evidenceIds": ["ev_acme_about", "ev_acme_jobs"],
      "hardUnknownFlags": [],
      "contactCategory": "published_shared",
      "contactTier": "verified"
    }
  ]
}
```

---

`mode` is decided once per request. When FastEmbed or the catalog vectors are unavailable, or inference fails for any reason other than capacity (`429`), the whole request is ranked in `lexical` mode and `modeReason` explains why; raw scores are never mixed across modes.

---

## 5. `POST /api/v1/drafts`

Generates a grounded 3-angle draft without storing state server-side.

**Request**:
```json
{
  "affiliationId": "aff_acme_asha_rao",
  "profileVersion": 1,
  "catalogRelease": "rel_20261206_12849641",
  "angle": "builder_proof_of_work",
  "candidateName": "Aarav Sharma",
  "confirmedFacts": {
    "skills": ["Python", "FastAPI", "SQL"],
    "projects": [
      {
        "id": "prj_1",
        "title": "Semantic Document Search Service",
        "summary": "Built a FastAPI + SQLite retrieval service indexing technical PDFs with sub-50ms search."
      }
    ],
    "institutions": ["NIT Trichy"],
    "pastEmployers": [],
    "interests": ["fintech", "developer tools"],
    "targetRoles": ["Backend Engineer"]
  }
}
```
(`angle` enum: `"builder_proof_of_work"`, `"product_insight"`, `"direct_role_ask"`.)

**Response `200`**:
```json
{
  "draftId": "drf_7b9f2c1a4e",
  "revision": 1,
  "affiliationId": "aff_acme_asha_rao",
  "profileVersion": 1,
  "catalogRelease": "rel_20261206_12849641",
  "angle": "builder_proof_of_work",
  "mode": "grounded_template",
  "subject": "FastAPI retrieval work for Acme Ledger backend systems",
  "body": "Hi Asha,\n\nI noticed Acme Ledger's open Backend / Platform Engineering signal [1] and your work building automated finance operations pipelines [2]...",
  "wordCount": 94,
  "claimMap": [
    {
      "clauseId": "cl_1",
      "citation": "[1]",
      "text": "I noticed Acme Ledger's open Backend / Platform Engineering signal [1] and your work building automated finance operations pipelines [2].",
      "status": "source_supported",
      "evidenceIds": ["ev_acme_jobs", "ev_acme_about"],
      "candidateFactIds": []
    }
  ],
  "warnings": []
}
```

---

## 6. `POST /api/v1/drafts/review`

Revalidates evidence freshness, diffs candidate edits against generated claims, rejects unresolved modified factual claims, and issues an HMAC-signed approval token bound to the fixed capture sink.

**Request**:
```json
{
  "draftId": "drf_7b9f2c1a4e",
  "revision": 2,
  "affiliationId": "aff_acme_asha_rao",
  "profileVersion": 1,
  "catalogRelease": "rel_20261206_12849641",
  "subject": "FastAPI retrieval work for Acme Ledger backend systems",
  "body": "Hi Asha, ...",
  "generatedClaimMap": [ "..." ],
  "confirmedUserClauses": [],
  "confirmedFacts": { "..." }
}
```

**Response `200`**:
```json
{
  "draftId": "drf_7b9f2c1a4e",
  "revision": 2,
  "canonicalDigest": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "approvalToken": "eyJkcmFmdElkIjoi...",
  "issuedAt": "2026-12-05T18:15:00Z",
  "expiresAt": "2026-12-05T18:30:00Z",
  "fixedCaptureSink": "capture-sink@example.invalid",
  "claimSummary": {
    "sourceSupported": 3,
    "userConfirmed": 0,
    "unresolved": 0
  },
  "evaluatedClaims": [ "..." ]
}
```
`generatedClaimMap` is advisory. The server regenerates the grounded clause bank for all three angles from `confirmedFacts` and the live catalog; a body segment is `source_supported` only if it matches that server-side bank. Evidence IDs in the client map are still re-checked, so a draft citing since-revoked evidence returns `409 STALE_OR_REVOKED_EVIDENCE`. Greetings, recognised sign-offs and the signature line directly after a sign-off are the only segments exempt from review.

If any modified/added clause is unconfirmed, returns `422` with `code: "UNRESOLVED_CLAIMS"` and the exact unresolved clause texts so the UI can highlight them for confirmation or removal.

---

## 7. `POST /api/v1/capture`

Verifies the approval token signature, expiry, and current `catalogRelease`, recomputes `canonicalDigest` over the submitted content plus the signed claim-manifest digest and approval window, and checks every bound field (`draftId`, `revision`, `profileVersion`, `affiliationId`, `catalogRelease`), then returns a deterministic RFC 5322 `.eml` capture addressed strictly to `example.invalid`.

**Request** (note: `recipient`, `to`, `cc`, `bcc`, `attachments` are forbidden by schema!):
```json
{
  "draftId": "drf_7b9f2c1a4e",
  "revision": 2,
  "affiliationId": "aff_acme_asha_rao",
  "profileVersion": 1,
  "catalogRelease": "rel_20261206_12849641",
  "subject": "FastAPI retrieval work for Acme Ledger backend systems",
  "body": "Hi Asha, ...",
  "canonicalDigest": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "approvalToken": "eyJkcmFmdElkIjoi..."
}
```

**Response `200`**:
```json
{
  "captureId": "cap_e3b0c44298fc1c14",
  "state": "TEST_CAPTURED",
  "capturedAt": "2026-12-05T18:15:00Z",
  "intendedAffiliationId": "aff_acme_asha_rao",
  "revision": 2,
  "fixedCaptureSink": "capture-sink@example.invalid",
  "messageId": "<unqueued-e3b0c44298fc1c149afbf4c8@example.invalid>",
  "emlFilename": "unqueued-cap_e3b0c44298fc1c14-rev2.eml",
  "mime": "From: Unqueued Draft Preview <noreply-draft@example.invalid>\r\nTo: Capture Sink <capture-sink@example.invalid>\r\n..."
}
```
