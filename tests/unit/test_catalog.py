"""Catalog integrity, SQLite read-only mode, FK enforcement, and freshness tests."""

from __future__ import annotations

import csv
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from backend.catalog import CatalogStore, compute_is_stale, open_readonly_connection
from backend.config import ROOT_DIR, Settings
from scripts.import_catalog import build_sqlite_catalog, validate_seed_directory


def test_real_seed_meets_diversity_and_scale_floors() -> None:
    seed_dir = ROOT_DIR / "data" / "seed"
    accepted, rejections = validate_seed_directory(seed_dir)
    assert rejections == []
    companies = accepted["companies"]
    affiliations = accepted["affiliations"]
    evidence = accepted["evidence"]

    assert len(companies) >= 15
    assert len(affiliations) >= 20
    cities = {c["city"] for c in companies}
    assert len(cities) >= 3
    non_blr = sum(1 for c in companies if c["city"].lower() != "bengaluru")
    assert non_blr / len(companies) >= 0.5
    source_families = {e["source_family"] for e in evidence}
    assert len(source_families) >= 2


def test_sqlite_readonly_and_foreign_keys_per_connection(isolated_settings: Settings) -> None:
    conn = open_readonly_connection(isolated_settings.catalog_db_path)
    try:
        fk_row = conn.execute("PRAGMA foreign_keys;").fetchone()
        assert fk_row is not None and int(fk_row[0]) == 1

        j_row = conn.execute("PRAGMA journal_mode;").fetchone()
        assert j_row is not None and str(j_row[0]).lower() == "delete"

        with pytest.raises(sqlite3.OperationalError):
            conn.execute("INSERT INTO founders (id, display_name) VALUES ('fnd_bad', 'Test')")
    finally:
        conn.close()


def test_importer_rejects_dangling_fk_duplicate_current_and_email_literal(tmp_path: Path) -> None:
    seed_dir = tmp_path / "seed"
    shutil.copytree(ROOT_DIR / "data" / "seed", seed_dir)

    # 1. Add duplicate current affiliation
    aff_path = seed_dir / "affiliations.csv"
    with aff_path.open("r", encoding="utf-8", newline="") as f:
        aff_rows = list(csv.DictReader(f))
        aff_fields = list(aff_rows[0].keys())
    dup = dict(aff_rows[0])
    dup["id"] = "aff_dup_current_test"
    dup["role"] = "Different Role Same Current Pair"
    aff_rows.append(dup)
    with aff_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=aff_fields)
        w.writeheader()
        w.writerows(aff_rows)

    # 2. Add dangling signal evidence + email literal row in evidence
    ev_path = seed_dir / "evidence.csv"
    with ev_path.open("r", encoding="utf-8", newline="") as f:
        ev_rows = list(csv.DictReader(f))
        ev_fields = list(ev_rows[0].keys())
    orphan = dict(ev_rows[0])
    orphan["id"] = "ev_orphan_sig"
    orphan["subject_type"] = "signal"
    orphan["subject_id"] = "sig_does_not_exist"
    ev_rows.append(orphan)

    pii = dict(ev_rows[0])
    pii["id"] = "ev_email_leak"
    pii["value_json"] = '{"summary": "Contact founder@realcompany.in"}'
    ev_rows.append(pii)

    with ev_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ev_fields)
        w.writeheader()
        w.writerows(ev_rows)

    accepted, rejections = validate_seed_directory(seed_dir)
    codes = {r["error_code"] for r in rejections}
    assert "DUPLICATE_CURRENT_AFFILIATION" in codes
    assert "DANGLING_SUBJECT_REFERENCE" in codes
    assert "FORBIDDEN_EMAIL_LITERAL" in codes
    assert len(accepted["companies"]) == 30


def test_sqlite_atomic_backup_integrity_check(isolated_settings: Settings) -> None:
    conn = sqlite3.connect(str(isolated_settings.catalog_db_path))
    try:
        res = conn.execute("PRAGMA integrity_check;").fetchone()
        fk = conn.execute("PRAGMA foreign_key_check;").fetchall()
        assert res and res[0] == "ok"
        assert fk == []
    finally:
        conn.close()


def test_dynamic_ttl_freshness_and_revoked_exclusion(isolated_settings: Settings) -> None:
    now = datetime(2026, 12, 5, 16, 20, 0, tzinfo=UTC)
    assert not compute_is_stale("2026-12-05T16:20:00Z", "2026-12-19T16:20:00Z", 14, now)
    assert compute_is_stale(
        "2026-11-01T16:20:00Z",
        (now - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        14,
        now,
    )
    assert compute_is_stale("2026-11-01T16:20:00Z", None, 14, now)

    store = CatalogStore(isolated_settings)
    all_affs = store.list_active_affiliations(now=now)
    assert len(all_affs) >= 20
    # Ensure null publishedAt stays None rather than synthesized
    for rec in all_affs[:5]:
        assert any(ev.publishedAt is None for ev in rec.evidence)


def test_build_sqlite_rolls_back_on_fk_violation(tmp_path: Path) -> None:
    bad_accepted = {
        "companies": [],
        "founders": [],
        "affiliations": [
            {
                "id": "aff_bad",
                "founder_id": "fnd_missing",
                "company_id": "cmp_missing",
                "role": "CEO",
                "status": "current",
                "background_json": "{}",
            }
        ],
        "evidence": [],
        "signals": [],
    }
    target = tmp_path / "should_not_exist.db"
    with pytest.raises(sqlite3.IntegrityError):
        build_sqlite_catalog(bad_accepted, target)
    assert not target.exists()


@pytest.mark.parametrize(
    ("family", "url", "ok"),
    [
        ("company_official", "https://www.bluecopa.com/about", True),
        ("company_official", "https://ats.bluecopa.com/jobs", True),
        ("company_official", "https://jobs.ashbyhq.com/composio", True),
        ("company_official", "https://www.ycombinator.com/companies/infer", False),
        ("vc_portfolio", "https://www.bluecopa.com/about", False),
        ("vc_portfolio", "https://blume.vc/discovery/location%3Achennai", True),
        ("yc_directory", "https://www.ycombinator.com/companies/infer/jobs", True),
        ("yc_directory", "https://notycombinator.com.evil.example/x", False),
        ("made_up_family", "https://www.bluecopa.com/about", False),
    ],
)
def test_source_family_must_describe_the_source_url(family: str, url: str, ok: bool) -> None:
    from scripts.import_catalog import source_family_mismatch

    assert (source_family_mismatch(family, url, {"bluecopa.com", "composio.dev"}) is None) is ok


def test_importer_rejects_mislabeled_evidence_family(tmp_path: Path) -> None:
    seed = tmp_path / "seed"
    shutil.copytree(ROOT_DIR / "data" / "seed", seed)
    path = seed / "evidence.csv"
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    target = next(r for r in rows if r["predicate"] == "company_profile")
    target["source_family"] = "vc_portfolio"  # official company URL mislabeled as portfolio
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    _, rejections = validate_seed_directory(seed)
    assert [(r["record_id"], r["error_code"]) for r in rejections] == [
        (target["id"], "SOURCE_FAMILY_MISMATCH")
    ]


def test_release_id_is_stable_across_line_endings(tmp_path: Path) -> None:
    from scripts.import_catalog import write_manifest

    ids = []
    for variant, newline in (("lf", b"\n"), ("crlf", b"\r\n")):
        seed = tmp_path / variant
        shutil.copytree(ROOT_DIR / "data" / "seed", seed)
        (seed / "catalog_manifest.json").unlink()
        for csv_path in seed.glob("*.csv"):
            data = csv_path.read_bytes().replace(b"\r\n", b"\n")
            csv_path.write_bytes(data.replace(b"\n", newline))
        accepted, rejections = validate_seed_directory(seed)
        ids.append(write_manifest(seed, accepted, rejections))
    assert ids[0] == ids[1]
    assert ids[0].startswith("rel_")
