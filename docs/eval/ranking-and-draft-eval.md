# Ranking & Draft Grounding Evaluation

*Measured with `uv run python scripts/eval_rank.py --output docs/eval/latest-report.json` against catalog release `rel_20261206_45a85d22` (30 companies, 54 current founder affiliations; Python 3.12.9, FastEmbed `BAAI/bge-small-en-v1.5`, Windows 11 laptop CPU shared with other jobs during the run). Raw output: [`latest-report.json`](latest-report.json).*

## 1. Protocol

**Labels are independent of the ranker.** Graded relevance labels live in [`data/eval/ranking_labels.json`](../../data/eval/ranking_labels.json): for each evaluation profile, every company is graded `2` (strong domain and skill fit), `1` (plausible) or `0`, written from company summaries and reviewed stack tags with a one-line rationale per profile. An earlier version of this harness graded results *using the ranker's own feature scores*, which made every mode look alike; that circular grading was removed.

**Five profiles**: backend/finance data systems, AI infrastructure & agent tooling, voice AI & real-time audio, frontend & browser media, and climate/energy telemetry ML. Each has skills, one project written in domain language, interests and target roles.

**Company-level scoring.** Co-founders share a company label, so the ranked list is collapsed to distinct companies in rank order before computing `Precision@5` (grade ≥ 1) and `nDCG@5` (gain `2^g − 1`, ideal over all 30 companies). This matches how Discover groups founders by company.

**Modes**: `hybrid_semantic` (FastEmbed project similarity), `lexical` (token-overlap fallback), and `exact_tag_only` (projects removed; only structured tags, timing and preferences).

**Latency**: each request is warmed once, then timed 10 times; the median and nearest-rank p95 are reported (not the cold first call).

## 2. Ranking results

| Mode | Mean P@5 | Mean nDCG@5 | Warm median (ms) | Warm p95 (ms) |
|---|---|---|---|---|
| `hybrid_semantic` | `0.68` | **`0.736`** | `26.0` | `54.6` |
| `lexical` | `0.68` | `0.736` | `9.0` | `12.2` |
| `exact_tag_only` | `0.60` | `0.592` | `7.4` | `12.1` |

Quality is identical to the previous release (`rel_20261205_e78b9a6f`): the contact data changed, and contact never affects ranking. Latency is higher than that run's (`17.1` ms semantic median); the laptop was also running other work during this run, so the two sets of timings are not directly comparable.

Per-profile nDCG@5 (semantic / lexical / exact-tag):

| Profile | Semantic | Lexical | Exact-tag | Notes |
|---|---|---|---|---|
| Backend / finance data | `0.780` | `0.754` | `0.754` | Bluecopa, Lentra, Cashflo in the top 5 |
| AI infra & agents | `0.542` | `0.557` | `0.417` | Weakest: Cardboard (a browser video editor) ranks 2nd on generic `python`/`rust`/`typescript` overlap |
| Voice & speech | `0.861` | `0.861` | `0.282` | Project text recovers Navana and Squadstack that tags miss |
| Frontend & media | `0.913` | `0.922` | `0.922` | Cardboard first in every mode |
| Climate telemetry | `0.585` | `0.585` | `0.585` | Only Coulomb is a strong match; GreenGrahi (biotech) not recovered |

**Against target.** The product target of Precision@5 ≥ 0.8 is **not met** (0.68): two of five profiles (AI infra, climate) have weak top-5 lists. CI guards the measured level as a regression floor (P@5 ≥ 0.6, nDCG@5 ≥ 0.7, text-based modes must beat tags-only) rather than asserting the target.

**What this shows.** Using project text (semantic *or* lexical) lifts nDCG@5 by **+0.14** over tags alone, driven mostly by the voice profile. On this 30-company catalog the semantic model **ties** the lexical fallback; it does not yet beat it. Semantic mode stays the default because it orders companies best when the candidate's wording differs from catalog wording (it is the only mode that puts TrueFoundry and CoEdge first by raw project similarity for the AI-infra profile), but that advantage is not yet visible in the top-5 metric, and the report says so.

## 3. Experiments that were measured and rejected

| Change | Mean nDCG@5 (semantic) | Decision |
|---|---|---|
| Baseline: tag overlap / company tags; project `f = clamp(cos, 0, 1)` | `0.736` | Kept |
| Tag overlap weighted by inverse company frequency (rare tags count more) | `0.681` | **Rejected**: worse in 3 of 5 profiles |
| Declared cosine rescale `f = clamp((cos − 0.5) / 0.3, 0, 1)` | `0.758` | **Not adopted**: +0.02 is within noise for 5 profiles and below the +0.05 adoption bar |
| Rescale `(cos − 0.55) / 0.2` | `0.723` | Rejected |

BGE-small cosine similarities for these profiles cluster between `0.50` and `0.75`, so the project feature spreads only about 4 of its 30 points across companies. Calibrating that band needs more labeled profiles than five; it is the first ranking change to revisit once more labels exist.

## 4. Synthetic catalog scaling (scorer + sort, lexical)

| Catalog size | Median (ms) | p95 (ms) |
|---|---|---|
| `N = 100` affiliations | `18.1` | `28.5` |
| `N = 1,000` affiliations | `175.9` | `252.5` |

Exact scoring stays well under the 500 ms p95 target at 1,000 affiliations; no vector index is needed at this scale.

## 5. Draft grounding audit

Five drafts across five companies, three angles and two profile densities. Each is reviewed untouched (must have 0 unresolved segments) and then with an injected unsupported claim (must be flagged).

| Case | Angle | Profile | Words | Clauses (all sourced) | Unresolved (clean) | Injected claim flagged | Result |
|---|---|---|---|---|---|---|---|
| Bluecopa | `builder_proof_of_work` | rich | `110` | `5 / 5` | `0` | yes | PASS |
| Spendflo | `product_insight` | rich | `100` | `5 / 5` | `0` | yes | PASS |
| Neysa | `direct_role_ask` | rich | `98` | `4 / 4` | `0` | yes | PASS |
| Freightify | `direct_role_ask` | sparse (one skill) | `75` | `3 / 3` | `0` | yes | PASS |
| Coulomb AI | `builder_proof_of_work` | rich | `105` | `4 / 4` | `0` | yes | PASS |

Beyond these five, `tests/unit/test_drafts.py` renders all 54 founders × 3 angles × 5 profiles (810 drafts) and checks the 70–130 word budget, plain-language copy, and citation kinds on every one.

## 6. Limitations

- Five profiles and 30 companies are a small sample; the labels are the author's judgment, not a blind multi-rater set.
- Labels are per company; they do not judge whether a particular co-founder is the best person to contact.
- Latency was measured on a laptop, not the hosting target.
