"""Shared pytest fixtures for isolated unit and end-to-end tests."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from backend.api import create_app
from backend.config import ROOT_DIR, Settings
from fastapi.testclient import TestClient
from scripts.import_catalog import main as import_catalog_main


@pytest.fixture(scope="session")
def test_catalog_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build an isolated copy of the curated catalog in lexical mode for fast test runs."""
    base = tmp_path_factory.mktemp("catalog_fixture")
    seed_copy = base / "seed"
    shutil.copytree(ROOT_DIR / "data" / "seed", seed_copy)
    db_path = base / "catalog.db"
    rc = import_catalog_main(["--seed-dir", str(seed_copy)])
    assert rc == 0 or db_path.exists()
    # Explicitly compile DB into base / catalog.db via Settings override
    return base


@pytest.fixture()
def isolated_settings(tmp_path: Path) -> Settings:
    """Provide per-test isolated settings with real curated seed compiled to tmp_path/catalog.db."""
    seed_dir = tmp_path / "seed"
    shutil.copytree(ROOT_DIR / "data" / "seed", seed_dir)
    db_path = tmp_path / "catalog.db"
    vec_path = tmp_path / "catalog_vectors.npz"
    manifest_path = seed_dir / "catalog_manifest.json"

    from scripts.import_catalog import build_sqlite_catalog, validate_seed_directory, write_manifest

    accepted, rejections = validate_seed_directory(seed_dir)
    assert not rejections
    write_manifest(seed_dir, accepted, rejections)
    build_sqlite_catalog(accepted, db_path)

    return Settings(
        host="127.0.0.1",
        port=8000,
        catalog_db_path=db_path,
        catalog_manifest_path=manifest_path,
        vectors_path=vec_path,
        model_cache_dir=ROOT_DIR / ".models_cache",
        rank_mode="lexical",
        approval_ttl_seconds=900,
    )


@pytest.fixture()
def api_client(isolated_settings: Settings) -> TestClient:
    app = create_app(isolated_settings)
    return TestClient(app)


@pytest.fixture()
def live_semantic_client() -> TestClient:
    """Client backed by the real prebuilt catalog.db and FastEmbed 384-dim vectors."""
    settings = Settings.from_env()
    app = create_app(settings)
    return TestClient(app)
