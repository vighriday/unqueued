# Ranking & Draft Grounding Evaluation

> **Status**: Evaluation protocol ready; quantitative tables below remain `NOT YET MEASURED` until `scripts/eval_rank.py` and draft grounding audits execute against the built catalog.

## 1. Evaluation Protocol

1. **Hybrid Semantic vs Lexical vs Exact-Tag Baseline**:
   - Evaluate `3–5` distinct synthetic candidate profiles (e.g., Backend/AI Infrastructure, Full-Stack/Product Design, Fintech/Data Systems, Sparse/No-Projects Profile) across top-5 ranked affiliations.
   - Grade relevance reasons `0` (irrelevant), `1` (plausible), `2` (strong grounded fit), and compute `Precision@5` (grade `>= 1`) and `nDCG@5`.
2. **Latency & Scaling Benchmark**:
   - Measure cold model startup, warm single-query ranking latency (`p50`, `p95`), and `N=100` / `N=1000` synthetic catalog throughput on target hardware.
3. **Draft Grounding & Edit-Diff Audit**:
   - Audit `>= 5` generated drafts spanning all three outreach angles (`builder_proof_of_work`, `product_insight`, `direct_role_ask`), including no-common-ground and stale-signal edge cases.
   - Verify `100%` of machine-generated factual clauses trace to confirmed candidate facts or non-revoked catalog evidence.

---

## 2. Measured Ranking Results

*Pending execution of `python scripts/eval_rank.py`.*

| Mode | Profiles Evaluated | Mean Precision@5 | Mean nDCG@5 | Warm Query p95 (ms) | Notes |
|---|---|---|---|---|---|
| `hybrid_semantic` (`BAAI/bge-small-en-v1.5`) | `Pending` | `Pending` | `Pending` | `Pending` | — |
| `lexical` (fallback) | `Pending` | `Pending` | `Pending` | `Pending` | — |
| `exact_tag_only` (ablation) | `Pending` | `Pending` | `Pending` | `Pending` | — |

---

## 3. Draft Grounding Audit

*Pending automated & manual audit script output.*

| Draft Case | Angle | Word Count | Source-Supported Clauses | Unresolved on Edit Detection | Result |
|---|---|---|---|---|---|
| `Pending` | — | — | — | — | — |
