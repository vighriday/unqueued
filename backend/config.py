"""Runtime settings and startup-scoped security primitives."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

FIXED_CAPTURE_SINK = "capture-sink@example.invalid"
FIXED_CAPTURE_SENDER = "noreply-draft@example.invalid"
RANK_VERSION = "hybrid-v1"

SIGNAL_TTL_DAYS = 14
AFFILIATION_TTL_DAYS = 90
CONTACT_TTL_DAYS = 30


def _parse_origins(raw: str) -> tuple[str, ...]:
    items = [part.strip().rstrip("/") for part in raw.split(",") if part.strip()]
    return tuple(items)


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from environment variables."""

    host: str = "127.0.0.1"
    port: int = 8000
    catalog_db_path: Path = ROOT_DIR / "data" / "catalog.db"
    catalog_manifest_path: Path = ROOT_DIR / "data" / "seed" / "catalog_manifest.json"
    vectors_path: Path = ROOT_DIR / "data" / "catalog_vectors.npz"
    model_cache_dir: Path = ROOT_DIR / ".models_cache"
    model_name: str = "BAAI/bge-small-en-v1.5"
    rank_mode: str = "auto"  # "auto" | "hybrid_semantic" | "lexical"
    allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    )
    approval_ttl_seconds: int = 900
    max_json_bytes: int = 65536
    max_concurrent_inferences: int = 2
    hmac_secret: bytes = field(default_factory=lambda: secrets.token_bytes(32), repr=False)

    @classmethod
    def from_env(cls) -> Settings:
        def _resolve_path(env_key: str, default: Path) -> Path:
            val = os.getenv(env_key, "").strip()
            if not val:
                return default
            p = Path(val)
            return p if p.is_absolute() else (ROOT_DIR / p)

        default_origins = ",".join(
            [
                "http://127.0.0.1:8000",
                "http://localhost:8000",
                "http://127.0.0.1:5173",
                "http://localhost:5173",
            ]
        )
        render_external = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
        origins_raw = os.getenv("UNQUEUED_ALLOWED_ORIGINS", default_origins)
        origins = list(_parse_origins(origins_raw))
        if render_external and render_external not in origins:
            origins.append(render_external)

        rank_mode = os.getenv("UNQUEUED_RANK_MODE", "auto").strip().lower()
        if rank_mode not in {"auto", "hybrid_semantic", "lexical"}:
            rank_mode = "auto"

        port = int(os.getenv("PORT", os.getenv("UNQUEUED_PORT", "8000")))
        host = os.getenv("UNQUEUED_HOST", "127.0.0.1").strip() or "127.0.0.1"
        ttl = max(60, int(os.getenv("UNQUEUED_APPROVAL_TTL_SECONDS", "900")))
        max_bytes = max(1024, int(os.getenv("UNQUEUED_MAX_JSON_BYTES", "65536")))

        return cls(
            host=host,
            port=port,
            catalog_db_path=_resolve_path("UNQUEUED_CATALOG_DB", ROOT_DIR / "data" / "catalog.db"),
            catalog_manifest_path=_resolve_path(
                "UNQUEUED_CATALOG_MANIFEST", ROOT_DIR / "data" / "seed" / "catalog_manifest.json"
            ),
            vectors_path=_resolve_path(
                "UNQUEUED_VECTORS_PATH", ROOT_DIR / "data" / "catalog_vectors.npz"
            ),
            model_cache_dir=_resolve_path("UNQUEUED_MODEL_CACHE_DIR", ROOT_DIR / ".models_cache"),
            rank_mode=rank_mode,
            allowed_origins=tuple(origins),
            approval_ttl_seconds=ttl,
            max_json_bytes=max_bytes,
        )
