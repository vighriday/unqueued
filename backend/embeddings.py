"""Quantized FastEmbed semantic retrieval and deterministic lexical fallback."""

from __future__ import annotations

import logging
import re
import threading
from pathlib import Path
from typing import Protocol

import numpy as np

from backend.config import Settings
from backend.errors import AppError

logger = logging.getLogger("unqueued.embeddings")

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.-]{1,}")
STOPWORDS = frozenset(
    {
        "and",
        "the",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "using",
        "built",
        "build",
        "platform",
        "system",
        "systems",
        "service",
        "services",
        "india",
        "team",
        "company",
        "startup",
        "work",
        "based",
    }
)


def tokenize_lexical(text: str) -> set[str]:
    return {
        tok
        for tok in TOKEN_RE.findall(text.lower())
        if len(tok) >= 2 and tok not in STOPWORDS
    }


def lexical_overlap_score(query_texts: list[str], target_text: str) -> float:
    """Compute bounded [0, 1] token overlap between candidate projects and company text."""
    target_tokens = tokenize_lexical(target_text)
    if not target_tokens or not query_texts:
        return 0.0
    best = 0.0
    for q in query_texts:
        q_tokens = tokenize_lexical(q)
        if not q_tokens:
            continue
        inter = len(q_tokens & target_tokens)
        if inter == 0:
            continue
        # Recall-weighted overlap clamped cleanly into [0, 1].
        denom = math_sqrt_denom(len(q_tokens), len(target_tokens))
        score = min(1.0, max(0.0, inter / denom))
        if score > best:
            best = score
    return round(best, 6)


def math_sqrt_denom(a: int, b: int) -> float:
    return float(np.sqrt(max(1, a) * max(1, b)))


def validate_and_normalize_vectors(arr: np.ndarray, expected_dim: int = 384) -> np.ndarray:
    """Ensure embedding matrix is finite, 2D, correct dimension, and unit-L2 normalized."""
    mat = np.asarray(arr, dtype=np.float32)
    if mat.ndim != 2 or mat.shape[1] != expected_dim:
        raise ValueError(f"Expected embedding shape (N, {expected_dim}), got {mat.shape}.")
    if not np.all(np.isfinite(mat)):
        raise ValueError("Non-finite NaN or Inf encountered in embeddings.")
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    if np.any(norms <= 1e-8) or not np.all(np.isfinite(norms)):
        raise ValueError("Zero-norm or non-finite vector encountered in embeddings.")
    normalized = mat / norms
    if not np.all(np.isfinite(normalized)):
        raise ValueError("Normalized embeddings contain non-finite values.")
    return normalized


class EmbeddingProvider(Protocol):
    """Protocol for encoding text snippets into normalized embedding matrices."""

    @property
    def ready(self) -> bool: ...

    @property
    def mode(self) -> str: ...

    @property
    def model_version(self) -> str: ...

    def embed_texts(self, texts: list[str]) -> np.ndarray: ...


class FastEmbedRuntime:
    """Thread-safe FastEmbed wrapper with precomputed catalog vector index."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._semaphore = threading.BoundedSemaphore(settings.max_concurrent_inferences)
        self._model: object | None = None
        self._init_error: str | None = None
        self._catalog_release: str | None = None
        self._company_vectors: dict[str, np.ndarray] = {}

    def _try_load_model(self) -> object | None:
        if self._settings.rank_mode == "lexical":
            self._init_error = "Configured in lexical mode."
            return None
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                import fastembed  # noqa: PLC0415

                cache_dir = self._settings.model_cache_dir
                local_only = cache_dir.exists() and any(cache_dir.iterdir())
                self._model = fastembed.TextEmbedding(
                    model_name=self._settings.model_name,
                    cache_dir=str(cache_dir),
                    local_files_only=local_only,
                )
                self._init_error = None
            except Exception as exc:
                self._init_error = f"{type(exc).__name__}: {exc}"
                logger.warning("FastEmbed unavailable, falling back to lexical mode: %s", self._init_error)
                self._model = None
        return self._model

    def load_catalog_vectors(self, expected_release: str) -> bool:
        """Load precomputed company vectors if aligned with current catalog release."""
        vec_path: Path = self._settings.vectors_path
        if not vec_path.exists():
            return False
        try:
            with np.load(vec_path, allow_pickle=False) as data:
                release_arr = data["catalog_release"]
                release_id = str(release_arr.item() if release_arr.ndim == 0 else release_arr[0])
                if release_id != expected_release:
                    logger.warning(
                        "Vector release mismatch (%s != %s); falling back to lexical.",
                        release_id,
                        expected_release,
                    )
                    return False
                company_ids = [str(x) for x in data["company_ids"].tolist()]
                vectors = validate_and_normalize_vectors(data["vectors"], expected_dim=384)
                if len(company_ids) != vectors.shape[0]:
                    return False
                self._company_vectors = {
                    cid: vectors[idx] for idx, cid in enumerate(company_ids)
                }
                self._catalog_release = release_id
                return True
        except Exception as exc:
            logger.warning("Failed loading catalog vectors: %s", exc)
            self._company_vectors = {}
            self._catalog_release = None
            return False

    def is_semantic_ready(self, expected_release: str) -> bool:
        if self._settings.rank_mode == "lexical":
            return False
        model = self._try_load_model()
        if model is None:
            return False
        return not (
            (self._catalog_release != expected_release or not self._company_vectors)
            and not self.load_catalog_vectors(expected_release)
        )

    @property
    def mode(self) -> str:
        return "lexical" if self._settings.rank_mode == "lexical" else "hybrid_semantic"

    @property
    def model_version(self) -> str:
        return f"{self._settings.model_name}@fastembed-onnx"

    def active_rank_mode(self, expected_release: str) -> str:
        return "hybrid_semantic" if self.is_semantic_ready(expected_release) else "lexical"

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Embed non-empty capped texts under concurrency bounds."""
        cleaned = [t.strip()[:600] for t in texts if t and t.strip()]
        if not cleaned:
            raise ValueError("Cannot embed empty text list.")
        model = self._try_load_model()
        if model is None:
            raise AppError(
                status_code=503,
                code="SEMANTIC_MODEL_UNAVAILABLE",
                message="Semantic embedding model unavailable.",
            )
        acquired = self._semaphore.acquire(timeout=1.5)
        if not acquired:
            raise AppError(
                status_code=429,
                code="CAPACITY_EXCEEDED",
                message="Embedding inference capacity temporarily saturated; retry shortly.",
            )
        try:
            with self._lock:
                raw = list(model.embed(cleaned))  # type: ignore[attr-defined]
            return validate_and_normalize_vectors(np.asarray(raw, dtype=np.float32), expected_dim=384)
        finally:
            self._semaphore.release()

    def get_company_vector(self, company_id: str) -> np.ndarray | None:
        return self._company_vectors.get(company_id)
