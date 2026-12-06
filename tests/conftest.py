"""Shared pytest fixtures for isolated unit and end-to-end tests."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import NamedTuple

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


# Fictional measurements: only the shape mirrors what scripts/find_emails.py writes.
ENGINE_SUMMARY = {
    "is_measured": True,
    "attempted": 54,
    "tiers": {
        "verified": 6,
        "published": 3,
        "likely": 12,
        "guess": 20,
        "shared": 8,
        "none": 4,
        "stale": 1,
    },
    "found": 9,
    "waterfall": [
        {"stage": "published_site", "label": "Published on the company's website", "resolved": 3},
        {"stage": "none", "label": "Nothing usable", "resolved": 4},
    ],
    "mailbox": {"accepted": 6, "rejected": 2, "catch_all": 5, "blocked": 7, "not_tested": 34},
    "providers": {"google": 14, "microsoft": 5, "other": 11},
    "catch_all_domains": 4,
    "blocked_domains": 6,
    "accuracy": {"n": 40, "top1": 22, "top3": 31, "founder_n": 18, "founder_top1": 9},
    "accuracy_with_colleagues": {"n": 40, "top1": 30, "top3": 36, "founder_n": 18, "founder_top1": 14},
    "calibration": {"positive": "accepted", "negative": "rejected", "ambiguous": "catch_all"},
    "median_automated_seconds": 4.5,
    "manual_minutes_total": 36.5,
    "smtp_sessions": 25,
    "cash_inr": 0,
    "baseline": {"found": 2, "attempted": 54, "method": "manual check of official pages", "date": "2026-12-05"},
}  # fmt: skip
_CHECKED = "2026-12-05T16:20:00Z"
_VERIFIED_VALUE = {
    "category": "published_named",
    "dns_status": "valid_mx",
    "checked_at": _CHECKED,
    "method": "official_site_and_dns_mx",
    "tier": "verified",
    "mailbox": "accepted",
    "receipts": [
        {
            "kind": "site_page",
            "label": "Published on the company's website",
            "observedAt": _CHECKED,
        },
        {
            "kind": "mailbox_accepted",
            "label": "The company's mail server confirmed this mailbox exists",
            "observedAt": _CHECKED,
        },
    ],
}
_STALE_VALUE = {
    **_VERIFIED_VALUE,
    "tier": "stale",
    "mailbox": "rejected",
    "receipts": [
        {
            "kind": "mailbox_rejected",
            "label": "The company's mail server said this mailbox does not exist",
            "observedAt": _CHECKED,
        }
    ],
}
_LEGACY_VALUE = {  # a row written before the email engine: no tier, mailbox or receipts
    "category": "unresolved",
    "dns_status": "valid_mx",
    "checked_at": _CHECKED,
    "method": "official_site_and_dns_mx",
}


class EngineCatalog(NamedTuple):
    settings: Settings
    verified: str  # affiliation ids
    stale: str
    legacy: str


@pytest.fixture()
def engine_catalog(tmp_path: Path) -> EngineCatalog:
    """The curated seed with tiered contact evidence on two affiliations, one legacy row and an engine summary."""
    from scripts.import_catalog import build_sqlite_catalog, validate_seed_directory, write_manifest

    seed_dir = tmp_path / "seed"
    shutil.copytree(ROOT_DIR / "data" / "seed", seed_dir)
    path = seed_dir / "evidence.csv"
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    contacts = sorted(
        (r for r in rows if r["predicate"] == "contact_category"), key=lambda r: r["subject_id"]
    )
    for row, value in zip(contacts, (_VERIFIED_VALUE, _STALE_VALUE, _LEGACY_VALUE), strict=False):
        row["value_json"] = json.dumps(value)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    accepted, rejections = validate_seed_directory(seed_dir)
    assert not rejections
    write_manifest(seed_dir, accepted, rejections)
    manifest_path = seed_dir / "catalog_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["email_engine_summary"] = ENGINE_SUMMARY
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    db_path = tmp_path / "catalog.db"
    build_sqlite_catalog(accepted, db_path)
    settings = Settings(
        host="127.0.0.1",
        port=8000,
        catalog_db_path=db_path,
        catalog_manifest_path=manifest_path,
        vectors_path=tmp_path / "catalog_vectors.npz",
        model_cache_dir=ROOT_DIR / ".models_cache",
        rank_mode="lexical",
        approval_ttl_seconds=900,
    )
    return EngineCatalog(settings, *(c["subject_id"] for c in contacts[:3]))


@pytest.fixture()
def live_semantic_client() -> TestClient:
    """Client backed by the real prebuilt catalog.db and FastEmbed 384-dim vectors."""
    settings = Settings.from_env()
    app = create_app(settings)
    return TestClient(app)
