# Ranking & Draft Grounding Evaluation

*Measured directly via `uv run python scripts/eval_rank.py` against catalog release `rel_20261205_928fb9c0` (`54` active affiliations, Python `3.12.9`, FastEmbed `0.9.1`).*

## 1. Evaluation Protocol

1. **Hybrid Semantic vs Lexical vs Exact-Tag Ablation**:
   - Evaluated `3` candidate profiles (`Backend / Distributed Data Systems`, `AI Infrastructure & Agent Tooling`, `Voice AI & Real-Time Audio Systems`) across top-5 ranked affiliations.
   - Graded relevance deterministically (`0` = irrelevant, `1` = plausible domain/skill fit, `2` = strong multi-signal match), computing `Precision@5` (grade `>= 1`) and `nDCG@5`.
2. **Latency & Scaling Benchmark**:
   - Measured real warm request latency across the `54`-affiliation catalog plus synthetic `N=100` and `N=1000` catalog scaling runs.
3. **Draft Grounding & Edit-Diff Audit**:
   - Audited `5` generated drafts spanning all three outreach angles (`builder_proof_of_work`, `product_insight`, `direct_role_ask`) including a sparse-profile edge case and unconfirmed-metric edit injection.

---

## 2. Measured Ranking Results

| Mode | Profiles Evaluated | Mean Precision@5 | Mean nDCG@5 | Warm Median (ms) | Warm p95 (ms) | Notes |
|---|---|---|---|---|---|---|
| `hybrid_semantic` (`BAAI/bge-small-en-v1.5`) | `3` | `1.0000` | **`0.7604`** | `25.01` | `3285.69`* | `*` Includes cold ONNX session warm-up on first query; `+0.1347` nDCG@5 over exact-tag baseline |
| `lexical` (fallback) | `3` | `1.0000` | `0.7604` | `7.85` | `10.75` | Zero-ONNX deterministic token overlap fallback |
| `exact_tag_only` (ablation) | `3` | `1.0000` | `0.6257` | `5.28` | `5.50` | Projects omitted; structured tags & preferences only |

### Synthetic Catalog Scaling (Scorer + Tie-Sort)

| Catalog Size | Median Latency (ms) | p95 Latency (ms) |
|---|---|---|
| `N = 100` affiliations | `11.23` | `12.70` |
| `N = 1,000` affiliations | `117.80` | `167.12` |

---

## 3. Draft Grounding Audit

| Draft Case | Angle | Word Count | Source-Supported Clauses | Unresolved on Edit Injection | Result |
|---|---|---|---|---|---|
| `draft_1_cmp_atlan` | `builder_proof_of_work` | `112` | `4` (`0` unresolved clean) | `1` caught & blocked | `PASS` |
| `draft_2_cmp_atlan` | `product_insight` | `98` | `3` (`0` unresolved clean) | `1` caught & blocked | `PASS` |
| `draft_3_cmp_bitscale` | `direct_role_ask` | `97` | `3` (`0` unresolved clean) | `1` caught & blocked | `PASS` |
| `draft_4_cmp_atlan` (sparse profile) | `direct_role_ask` | `82` | `3` (`0` unresolved clean) | `1` caught & blocked | `PASS` |
| `draft_5_cmp_atlan` | `builder_proof_of_work` | `104` | `3` (`0` unresolved clean) | `1` caught & blocked | `PASS` |
