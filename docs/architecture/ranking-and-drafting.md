# Hybrid Ranking, Grounded Drafting & Safe Capture

## 1. Hybrid Ranking Formulation

### 1.1 Eligibility Filter
An affiliation is eligible if and only if:
- `company.active_status == "active"`
- `company.india_presence_type` is documented (`india_hq`, `india_team_and_hiring`, or `india_r_and_d`)
- `affiliation.status == "current"`
- All explicit **hard** candidate preferences either match (`true`) or are unknown on the company (`hardUnknownFlags` attached); explicit hard mismatches are excluded (`eligible = false`).

### 1.2 Feature Weights & Definitions

| Component | Weight | Known Rule (`f in [0, 1]`) | Unknown Rule (`null`) |
|---|---|---|---|
| **Skills & Role** | `35` | `|canonical(candidate_skills) ∩ canonical(company_and_signal_tags)| / |canonical(company_and_signal_tags)|` | Candidate has 0 confirmed skills OR company has 0 reviewed tags |
| **Project Relevance** | `30` | Semantic mode: `max_p clamp(dot(vec(project_p), vec(company)), 0.0, 1.0)` using L2-normalized 384-dim `BAAI/bge-small-en-v1.5` vectors. Lexical fallback: normalized token Jaccard/overlap over project text and company summary/tags. | Candidate has 0 confirmed project snippets OR company text vector missing |
| **Timing** | `15` | `1.0` if fresh (`expires_at > now`) `open_role` matching candidate target roles/skills; `0.5` if fresh `hiring_signal` / `product_launch` / `funding_context` or non-matching `open_role`; `0.0` if fresh `no_open_roles` explicitly evidenced. | No non-expired reviewed signals exist |
| **Preferences** | `15` | Four equal subfeatures (`3.75` each): `sector`, `role`, `location_or_remote`, `stage`. For each subfeature stated by candidate AND known on company: `1.0` on match, `0.0` on soft mismatch (`0.5` partial match e.g. India remote vs hybrid city). | Subfeature not stated by candidate OR company value is `null`/unknown |
| **Common Ground** | `5` | `1.0` if at least one verified overlap exists between confirmed candidate `{interests, institutions, past_employers, sectors}` and reviewed founder/company background; `0.0` if both sides have reviewed lists with explicit empty overlap. | Either candidate or founder reviewed background list is empty |

### 1.3 Interval Arithmetic & Tie-Breaking
Let `K` be the set of known features (counting individual known preference subfeatures of weight `3.75`):
- **Supported Fit Floor**: $L = \sum_{i \in K} w_i f_i$
- **Evidence Coverage**: $C = \sum_{i \in K} w_i \in [0, 100]$
- **Upper Potential**: $U = L + (100 - C)$

Sorting order: `(-L, -C, affiliation_id)` using exact double-precision floats. Display scores round `L` and `U` only at presentation while preserving exact floating values in API payloads.

**Worked Example**:
- `skills = 0.8` (`28.0`), `project = 0.6` (`18.0`), `timing = 1.0` (`15.0`), all four preferences stated with two matches and two mismatches (`f = 0.5` over the full `15` known weight, contributing `7.5`), `common_ground = null` (unknown).

  Note that the same `7.5` preference points can arise two ways with different coverage: two stated preferences that both match give `f = 1.0` over a known weight of `7.5` (coverage rises by `7.5`), while four stated preferences with two matches give `f = 0.5` over a known weight of `15` (coverage rises by `15`).
- With these values:
    - $L = 28.0 + 18.0 + 15.0 + 7.5 = 68.5$
    - $C = 35 + 30 + 15 + 15 = 95.0$
    - $U = 68.5 + (100 - 95.0) = 73.5$
- If `project` is also `null` (unknown):
    - $L = 28.0 + 15.0 + 7.5 = 50.5$
    - $C = 35 + 15 + 15 = 65.0$
    - $U = 50.5 + (100 - 65.0) = 85.5$

All values are strictly checked via `math.isfinite()`. Any `NaN` or `Inf` raises a domain validation error.

---

## 2. Grounded Drafting Pipeline

### 2.1 Clause Construction
1. **Proof of work** — the first confirmed project, quoted from the candidate's own words (first sentence, capped at 40 words). A summary that starts with a verb renders as "For my *Title* project, I built …"; otherwise "In my *Title* project: …". Without a project, overlapping confirmed skills are named instead. Cited `[2]`.
2. **Company context** — the reviewed company summary, rendered as "the … you're building at *Company*", backed by the fresh `company_profile` evidence (falling back to the founder-role source). Curator notes such as `selection_reason` never appear in messages, and contact or discovery evidence is never cited. Cited `[1]`.
3. **Why now** — only a fresh, reviewed signal, phrased by kind in plain language: open roles become "*Company* is hiring for … roles", team signals "is growing its … team", and launches "recently launched …". Funding context is never presented as a job opening.
4. **Common ground** — only verified overlap between the candidate and the founder's reviewed background ("I noticed we both studied at …"), backed by the founder-role evidence. Cited `[1][2]` because it joins founder evidence with the candidate's confirmed background.
5. **Stack overlap** — "I also work with A, B and C, which overlaps with your team's stack": it names only confirmed candidate skills that match the company's reviewed tags, and never claims a project used them. Cited `[1][2]` (company tags plus confirmed skills).
6. **Angles** — `builder_proof_of_work` leads with the company and proof, `product_insight` with the product (and any launch), and `direct_role_ask` with the open role or, if there is none, an explicitly exploratory note.
7. **Constraints** — subject `<= 70` characters truncated on a word boundary, no `RE:`/`FWD:`, no `
`/`
`, body `70–130` words. Over budget, optional sentences drop in this order: stack overlap, common ground, why-now (except in a role ask). Under budget, one non-factual intent sentence may be added; nothing is invented.

### 2.2 Conservative Edit Diff & Claim Meter
When `POST /api/v1/drafts/review` receives an edited `subject` and `body`:
- Each sentence/clause is normalized and compared against the generated/approved clause bank from `POST /api/v1/drafts`.
- Unchanged clauses whose underlying `evidenceIds` remain `reviewed` and unexpired stay `source_supported`.
- Modified or added clauses are classified as `unresolved` unless their exact normalized clause text or clause ID appears in `confirmedUserClauses`, in which case they are labeled `user_confirmed` (explicitly distinguished from `source_supported`).
- If any `unresolved` clauses exist, `POST /api/v1/drafts/review` returns HTTP `422` (`UNRESOLVED_CLAIMS`) detailing the unreviewed segments.

---

## 3. Approval & Deterministic MIME Capture

1. **Canonical Digest**:
   `SHA-256(canonical_json({draftId, revision, profileVersion, affiliationId, catalogRelease, subject, body, claimManifest, fixedCaptureSink, issuedAt, expiresAt}))`
2. **Approval Token**:
   `base64url(payload_json) + "." + base64url(HMAC_SHA256(startup_secret, payload_json))`
   Startup secret is generated via `secrets.token_bytes(32)` at server start (process restart invalidates prior tokens).
3. **Capture Invariants**:
   - `POST /api/v1/capture` forbids any extra keys (`recipient`, `to`, `cc`, `bcc`, `attachments`).
   - Validates signature, expiry, `catalogRelease == current_catalog_release`, and `canonicalDigest` equality against the submitted draft payload.
   - Constructs `email.message.EmailMessage` with:
     - `From: Unqueued Draft Preview <noreply-draft@example.invalid>`
     - `To: Capture Sink <capture-sink@example.invalid>`
     - `Subject: <validated single-line subject>`
     - `Date: <RFC 2822 timestamp of signed issuedAt>`
     - `Message-ID: <unqueued-{digest[:24]}@example.invalid>`
     - `X-Unqueued-Intended-Affiliation: <affiliationId>`
     - `X-Unqueued-Catalog-Release: <catalogRelease>`
     - `X-Unqueued-Draft-Revision: <revision>`
   - Deterministic `captureId = "cap_" + digest[:16]` and `capturedAt = issuedAt`. Replaying the identical `POST /api/v1/capture` call produces the exact same JSON response with zero side effects.
