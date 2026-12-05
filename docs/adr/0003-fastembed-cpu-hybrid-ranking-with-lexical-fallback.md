# ADR 0003: FastEmbed CPU Hybrid Ranking with Lexical Fallback

- **Status**: Accepted
- **Date**: 2026-12-05

## Context

Tag overlap alone misses valid alignment when a candidate describes a project in domain language (e.g., "automated bank ledger reconciliation") while a startup summarizes its stack differently ("finance operations observability"). Conversely, using a remote generative LLM API requires secret keys, incurs token costs, and risks non-deterministic hallucinated reasoning.

## Decision

1. Use `FastEmbed` quantized `BAAI/bge-small-en-v1.5` (384-dim ONNX CPU) to precompute catalog company embeddings offline during build (`data/catalog_vectors.npz`) and embed only confirmed candidate project snippets at request time using exact dot-product cosine similarity (`clamp(cosine, 0.0, 1.0)`).
2. Weight project semantic relevance at `30/100` inside a hybrid transparent formula alongside `35` Skills & Role, `15` Timing, `15` Preferences, and `5` Common Ground, preserving explicit `unknown` (`null`) bounds `[L, U]` and coverage `C`.
3. Provide a zero-dependency lexical fallback (`rankMode = "lexical"`) that activates cleanly if ONNX/model files are unavailable or memory-constrained, explicitly labeling the active mode in every API response.

## Consequences

- **Positive**: Zero API keys, fast CPU inference without a vector database or GPU, deterministic sorting (`-L, -C, affiliation_id`), and graceful degradation under tight memory limits.
- **Negative**: Raw cosine values between semantic and lexical modes are not numerically interchangeable and are explicitly distinguished in UI/API payloads via `mode`.
