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
  "catalogRelease": "rel_20261205_abc123",
  "semanticReady": true,
  "rankMode": "hybrid_semantic",
  "modelVersion": "BAAI/bge-small-en-v1.5@fastembed-onnx",
  "affiliationCount": 38,
  "companyCount": 26
}
```
(`rankMode` is `"hybrid_semantic"` when FastEmbed + precomputed vectors are active, or `"lexical"` in fallback mode.)

---

## 2. `GET /api/v1/catalog/stats`

Returns curated corpus distributions, freshness counts, sanitized aggregate contact pilot metrics, and transparent unit-economics assumptions.

**Response `200`**:
```json
{
  "catalogRelease": "rel_20261205_abc123",
  "generatedAt": "2026-12-05T18:00:00Z",
  "counts": {
    "companies": 26,
    "founders": 38,
    "affiliations": 38,
    "reviewedEvidence": 120,
    "signals": 28
  },
  "sourceFamilies": {
    "company_official": 26,
    "vc_portfolio": 18,
    "yc_directory": 8
  },
  "cities": {
    "Bengaluru": 11,
    "Hyderabad": 5,
    "Gurugram": 4,
    "Mumbai": 3,
    "Pune": 2,
    "Chennai": 1
  },
  "sectors": {
    "AI / Developer Tools": 10,
    "Fintech / FinOps": 6
  },
  "diversityMetrics": {
    "nonBengaluruCompanyShare": 0.577,
    "nonYcCompanyShare": 0.692,
    "distinctCities": 6,
    "distinctSourceFamilies": 3
  },
  "contactAuditSummary": {
    "isMeasured": true,
    "attempted": 38,
    "publishedNamed": 5,
    "publishedShared": 14,
    "unresolved": 18,
    "invalid": 1,
    "dnsValidAmongNamed": 5,
    "medianMinutesPerAttempt": 1.2
  },
  "costEstimates": {
    "isAssumption": true,
    "currency": "INR",
    "assumedHourlyRateInr": 300,
    "keylessHybridPer1kAttemptsInr": 6000,
    "notes": "Assumes 1.2 min/attempt at INR 300/hr; API cash cost INR 0."
  }
}
```

---

## 2b. `GET /api/v1/catalog/companies`

Company-level view of the active catalog used by the hub map and catalog browser.

**Response `200`** (abridged):
```json
{
  "catalogRelease": "rel_20261205_e78b9a6f",
  "companies": [
    {
      "id": "cmp_bluecopa",
      "name": "Bluecopa",
      "canonicalDomain": "bluecopa.com",
      "city": "Hyderabad",
      "hub": "Hyderabad",
      "sector": "Fintech / FinOps",
      "stage": "Series A",
      "indiaPresenceType": "india_hq",
      "summary": "AI-native finance operations and automated business observability SaaS platform.",
      "skillTags": ["python", "sql", "fastapi", "distributed-systems", "finops"],
      "founders": [
        { "affiliationId": "aff_bluecopa_satya_buddhavarapu", "displayName": "Satya Prakash Buddhavarapu", "role": "Co-Founder & CEO", "contactCategory": "unresolved" }
      ],
      "primarySignal": { "id": "sig_bluecopa_1", "kind": "open_role", "title": "Engineering & Product Open Roles", "isStale": false, "...": "..." },
      "discovery": [
        { "sourceFamily": "vc_portfolio", "investor": "Blume Ventures", "sourceUrl": "https://blume.vc/bluecopa", "observedAt": "2026-12-05T21:30:00Z" }
      ],
      "sourceFamilies": ["company_official", "vc_portfolio"]
    }
  ]
}
```
`hub` groups New Delhi, Gurugram and Noida as `Delhi NCR`. `primarySignal` is the freshest signal by priority (`open_role` > `hiring_signal` > `product_launch` > `funding_context`).

---

## 3. `GET /api/v1/people/{affiliationId}`

Returns the full dossier for an `affiliationId` (`aff_...`), including company context, founder background, reviewed evidence links, dated signals, and sanitized `contactCategory` (no email strings).

**Response `200`**:
```json
{
  "affiliationId": "aff_bluecopa_satya",
  "founderId": "fnd_satya_prakash",
  "displayName": "Satya Prakash",
  "role": "Co-Founder & CTO",
  "status": "current",
  "background": {
    "summary": "Engineering leader focused on automated finance data pipelines and ledger reconciliation.",
    "pastEmployers": ["..."],
    "institutions": ["..."],
    "interests": ["fintech", "data engineering", "ai workflows"]
  },
  "company": {
    "id": "cmp_bluecopa",
    "name": "Bluecopa",
    "canonicalDomain": "bluecopa.com",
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
    "checkedAt": "2026-12-05T17:00:00Z",
    "isStale": false,
    "guidance": "Use official careers or shared team route; no named personal inbox published."
  },
  "evidence": [
    {
      "id": "ev_bluecopa_about",
      "predicate": "founder_role",
      "summary": "Listed as Co-Founder & CTO on official Bluecopa leadership page.",
      "sourceUrl": "https://www.bluecopa.com/about",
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
      "id": "sig_bluecopa_eng",
      "kind": "open_role",
      "title": "Backend / Platform Engineering",
      "summary": "Active technical openings on Bluecopa's official ATS board.",
      "roleTags": ["backend", "python", "sql"],
      "postedAt": null,
      "observedAt": "2026-12-05T16:10:00Z",
      "expiresAt": "2026-12-19T16:10:00Z",
      "isStale": false,
      "evidenceId": "ev_bluecopa_jobs"
    }
  ]
}
```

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
  "catalogRelease": "rel_20261205_abc123",
  "totalEligible": 28,
  "results": [
    {
      "affiliationId": "aff_bluecopa_satya",
      "founderName": "Satya Prakash",
      "founderRole": "Co-Founder & CTO",
      "companyId": "cmp_bluecopa",
      "companyName": "Bluecopa",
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
      "evidenceIds": ["ev_bluecopa_about", "ev_bluecopa_jobs"],
      "hardUnknownFlags": [],
      "contactCategory": "published_shared"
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
  "affiliationId": "aff_bluecopa_satya",
  "profileVersion": 1,
  "catalogRelease": "rel_20261205_abc123",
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
  "affiliationId": "aff_bluecopa_satya",
  "profileVersion": 1,
  "catalogRelease": "rel_20261205_abc123",
  "angle": "builder_proof_of_work",
  "mode": "grounded_template",
  "subject": "FastAPI retrieval work for Bluecopa backend systems",
  "body": "Hi Satya,\n\nI noticed Bluecopa's open Backend / Platform Engineering signal [1] and your work building automated finance operations pipelines [2]...",
  "wordCount": 94,
  "claimMap": [
    {
      "clauseId": "cl_1",
      "citation": "[1]",
      "text": "I noticed Bluecopa's open Backend / Platform Engineering signal [1] and your work building automated finance operations pipelines [2].",
      "status": "source_supported",
      "evidenceIds": ["ev_bluecopa_jobs", "ev_bluecopa_about"],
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
  "affiliationId": "aff_bluecopa_satya",
  "profileVersion": 1,
  "catalogRelease": "rel_20261205_abc123",
  "subject": "FastAPI retrieval work for Bluecopa backend systems",
  "body": "Hi Satya, ...",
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
  "affiliationId": "aff_bluecopa_satya",
  "profileVersion": 1,
  "catalogRelease": "rel_20261205_abc123",
  "subject": "FastAPI retrieval work for Bluecopa backend systems",
  "body": "Hi Satya, ...",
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
  "intendedAffiliationId": "aff_bluecopa_satya",
  "revision": 2,
  "fixedCaptureSink": "capture-sink@example.invalid",
  "messageId": "<unqueued-e3b0c44298fc1c149afbf4c8@example.invalid>",
  "emlFilename": "unqueued-cap_e3b0c44298fc1c14-rev2.eml",
  "mime": "From: Unqueued Draft Preview <noreply-draft@example.invalid>\r\nTo: Capture Sink <capture-sink@example.invalid>\r\n..."
}
```
