"""Catalog integrity, SQLite read-only mode, FK enforcement, and freshness tests."""

from __future__ import annotations

import csv
import json
import logging
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from backend.catalog import (
    CONTACT_GUIDANCE,
    CatalogStore,
    compute_is_stale,
    open_readonly_connection,
)
from backend.config import ROOT_DIR, Settings
from scripts.import_catalog import build_sqlite_catalog, validate_seed_directory

from tests.conftest import EngineCatalog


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


# --- contact tiers, mailbox status and receipts (never an address) ---------------------------


def _contact_evidence(store: CatalogStore, affiliation_id: str) -> str:
    dossier = store.get_person_dossier(affiliation_id)
    return next(e.summary for e in dossier.evidence if e.predicate == "contact_category")


def test_tier_mailbox_and_receipts_reach_the_dossier(engine_catalog: EngineCatalog) -> None:
    store = CatalogStore(engine_catalog.settings)
    contact = store.get_person_dossier(engine_catalog.verified).contact
    assert (contact.category, contact.tier, contact.mailbox) == (
        "published_named",
        "verified",
        "accepted",
    )
    assert [(r.kind, r.label, r.observedAt) for r in contact.receipts] == [
        ("site_page", "Published on the company's website", "2026-12-05T16:20:00Z"),
        (
            "mailbox_accepted",
            "The company's mail server confirmed this mailbox exists",
            "2026-12-05T16:20:00Z",
        ),
    ]
    assert contact.guidance == (
        "The company's mail server confirmed this mailbox exists. "
        "The address is kept private; test emails go to a capture sink."
    )
    assert _contact_evidence(store, engine_catalog.verified) == (
        "Contact: Mailbox confirmed · checked 2026-12-05"
    )

    stale = store.get_person_dossier(engine_catalog.stale).contact
    assert (stale.tier, stale.mailbox) == ("stale", "rejected")
    assert stale.guidance == "A published address is no longer accepted by the mail server."
    assert _contact_evidence(store, engine_catalog.stale) == (
        "Contact: Published address no longer accepted · checked 2026-12-05"
    )


def test_a_likely_route_lifted_by_a_prior_is_not_described_as_learned_here(
    engine_catalog: EngineCatalog,
) -> None:
    def receipt(kind: str, label: str) -> dict[str, str]:
        return {"kind": kind, "label": label, "observedAt": "2026-12-05T16:20:00Z"}

    learned = [
        receipt(
            "format_evidence", "Address format learned from 2 other address(es) at this company"
        ),
        receipt(
            "catch_all", "This server accepts every address, so the mailbox can't be confirmed"
        ),
    ]
    prior = [
        receipt("format_prior", "Common address pattern (not learned from this company)"),
        receipt(
            "catch_all", "This server accepts every address, so the mailbox can't be confirmed"
        ),
        receipt("avatar", "A public profile picture is registered to this address"),
    ]
    for receipts, guidance in (
        (learned, CONTACT_GUIDANCE["likely"]),
        (
            prior,
            "A common address pattern, backed by a public profile picture; "
            "the mailbox couldn't be confirmed.",
        ),
    ):
        _set_contact_value(
            engine_catalog.settings,
            engine_catalog.verified,
            tier="likely",
            mailbox="catch_all",
            receipts=receipts,
        )
        store = CatalogStore(engine_catalog.settings)
        contact = store.get_person_dossier(engine_catalog.verified).contact
        assert contact.tier == "likely" and contact.guidance == guidance


def test_contact_rows_without_a_tier_still_load(engine_catalog: EngineCatalog) -> None:
    store = CatalogStore(engine_catalog.settings)
    contact = store.get_person_dossier(engine_catalog.legacy).contact
    assert (contact.tier, contact.mailbox, contact.receipts) == (None, None, [])
    assert contact.guidance == CONTACT_GUIDANCE["unresolved"]  # the old per-category copy
    assert _contact_evidence(store, engine_catalog.legacy) == (
        "Sanitized contact observation: unresolved (DNS: valid_mx)"
    )


def test_contact_tier_reaches_every_company_founder(engine_catalog: EngineCatalog) -> None:
    founders = {
        f.affiliationId: f.contactTier
        for c in CatalogStore(engine_catalog.settings).list_companies().companies
        for f in c.founders
    }
    assert founders[engine_catalog.verified] == "verified"
    assert founders[engine_catalog.stale] == "stale"
    assert founders[engine_catalog.legacy] is None


def test_stats_expose_the_engine_summary_in_camel_case(engine_catalog: EngineCatalog) -> None:
    engine = CatalogStore(engine_catalog.settings).get_stats().emailEngine
    assert engine is not None
    dumped = engine.model_dump()
    assert (dumped["isMeasured"], dumped["attempted"], dumped["found"]) == (True, 54, 9)
    assert sum(dumped["tiers"].values()) == 54 and dumped["tiers"]["stale"] == 1
    assert dumped["mailbox"] == {
        "accepted": 6,
        "rejected": 2,
        "catchAll": 5,
        "blocked": 7,
        "notTested": 34,
    }
    assert dumped["waterfall"][0] == {
        "stage": "published_site",
        "label": "Published on the company's website",
        "resolved": 3,
    }
    assert dumped["accuracy"] == {"n": 40, "top1": 22, "top3": 31, "founderN": 18, "founderTop1": 9}
    assert dumped["accuracyWithColleagues"]["top1"] == 30
    assert dumped["calibration"] == {
        "positive": "accepted",
        "negative": "rejected",
        "ambiguous": "catch_all",
    }
    assert (dumped["catchAllDomains"], dumped["blockedDomains"], dumped["providers"]["google"]) == (
        4,
        6,
        14,
    )
    assert (dumped["medianAutomatedSeconds"], dumped["manualMinutesTotal"]) == (4.5, 36.5)
    assert (dumped["smtpSessions"], dumped["cashInr"]) == (25, 0)


def test_stats_engine_is_none_without_a_summary_and_calibration_may_be_null(
    engine_catalog: EngineCatalog,
) -> None:
    path = engine_catalog.settings.catalog_manifest_path
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["email_engine_summary"]["calibration"] = None
    path.write_text(json.dumps(manifest), encoding="utf-8")
    engine = CatalogStore(engine_catalog.settings).get_stats().emailEngine
    assert engine is not None and engine.calibration is None

    del manifest["email_engine_summary"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert CatalogStore(engine_catalog.settings).get_stats().emailEngine is None


def test_no_public_contact_output_contains_an_address(engine_catalog: EngineCatalog) -> None:
    store = CatalogStore(engine_catalog.settings)
    for rec in store.list_active_affiliations():
        assert "@" not in store.get_person_dossier(rec.affiliation_id).model_dump_json()
    assert "@" not in store.get_stats().model_dump_json()
    assert "@" not in store.list_companies().model_dump_json()


# --- a drifted manifest or evidence row degrades to "unknown", never a 500 --------------------


def _set_manifest_engine(settings: Settings, mutate) -> None:
    manifest = json.loads(settings.catalog_manifest_path.read_text(encoding="utf-8"))
    mutate(manifest["email_engine_summary"])
    settings.catalog_manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.pop("mailbox"),  # partial
        lambda e: e.update(mailbox=None),
        lambda e: e.update(accuracy="n/a"),
        lambda e: e.update(tiers={"verified": 1}),  # a tier missing
        lambda e: e.update(surprise=1),  # a key the contract does not know
        lambda e: e.update(attempted="many"),
        lambda e: e.update(baseline={"found": 2}),  # a half-written baseline
    ],
)
def test_a_drifted_engine_summary_yields_none_and_a_log_line(
    engine_catalog: EngineCatalog, mutate, caplog: pytest.LogCaptureFixture
) -> None:
    _set_manifest_engine(engine_catalog.settings, mutate)
    with caplog.at_level(logging.WARNING):
        stats = CatalogStore(engine_catalog.settings).get_stats()
    assert stats.emailEngine is None
    assert stats.contactAuditSummary.attempted > 0  # the rest of the stats still load
    assert "email_engine_summary" in caplog.text


def test_the_baseline_reaches_the_engine_summary(engine_catalog: EngineCatalog) -> None:
    baseline = {
        "found": 2,
        "attempted": 54,
        "method": "manual check of official pages",
        "date": "2026-12-05",
    }
    _set_manifest_engine(engine_catalog.settings, lambda e: e.update(baseline=baseline))
    engine = CatalogStore(engine_catalog.settings).get_stats().emailEngine
    assert engine is not None and engine.baseline is not None
    assert engine.baseline.model_dump() == baseline
    _set_manifest_engine(engine_catalog.settings, lambda e: e.pop("baseline"))
    engine = CatalogStore(engine_catalog.settings).get_stats().emailEngine
    assert engine is not None and engine.baseline is None  # an older manifest has none
    _set_manifest_engine(engine_catalog.settings, lambda e: e.update(baseline=None))
    engine = CatalogStore(engine_catalog.settings).get_stats().emailEngine
    assert engine is not None and engine.baseline is None  # an explicit null is the same


def _set_contact_value(settings: Settings, affiliation_id: str, **changes: object) -> None:
    con = sqlite3.connect(settings.catalog_db_path)
    try:
        sql = "SELECT value_json FROM evidence WHERE subject_id=? AND predicate='contact_category'"
        value = json.loads(con.execute(sql, (affiliation_id,)).fetchone()[0])
        value.update(changes)
        con.execute(
            "UPDATE evidence SET value_json=? WHERE subject_id=? AND predicate='contact_category'",
            (json.dumps(value), affiliation_id),
        )
        con.commit()
    finally:
        con.close()


def test_a_tier_name_is_not_a_category(engine_catalog: EngineCatalog) -> None:
    _set_contact_value(engine_catalog.settings, engine_catalog.legacy, category="verified")
    contact = (
        CatalogStore(engine_catalog.settings).get_person_dossier(engine_catalog.legacy).contact
    )
    assert contact.category == "unresolved" and contact.tier is None
    assert contact.guidance == CONTACT_GUIDANCE["unresolved"]  # not the tier's copy
    for junk in ("stale", "nonsense", None, 7):
        _set_contact_value(engine_catalog.settings, engine_catalog.legacy, category=junk)
        dossier = CatalogStore(engine_catalog.settings).get_person_dossier(engine_catalog.legacy)
        assert dossier.contact.category == "unresolved"


def test_a_mail_domain_receipt_is_a_known_kind(engine_catalog: EngineCatalog) -> None:
    mail_domain = {
        "kind": "mail_domain",
        "label": "The company's own pages publish email on a different domain from its website",
        "observedAt": "2026-12-05T16:20:00Z",
    }
    _set_contact_value(engine_catalog.settings, engine_catalog.verified, receipts=[mail_domain])
    contact = (
        CatalogStore(engine_catalog.settings).get_person_dossier(engine_catalog.verified).contact
    )
    assert [r.model_dump() for r in contact.receipts] == [mail_domain]


def test_malformed_receipts_are_skipped_not_a_server_error(engine_catalog: EngineCatalog) -> None:
    good = {
        "kind": "format_prior",
        "label": "Address pattern",
        "observedAt": "2026-12-05T16:20:00Z",
    }
    receipts = [
        {"kind": "site_page"},  # no label or date
        "junk",
        7,
        {"kind": ["site_page"], "label": "x", "observedAt": "d"},
        {"kind": "invented", "label": "x", "observedAt": "d"},
        {"kind": "site_page", "label": None, "observedAt": "d"},
        good,
    ]
    _set_contact_value(engine_catalog.settings, engine_catalog.verified, receipts=receipts)
    contact = (
        CatalogStore(engine_catalog.settings).get_person_dossier(engine_catalog.verified).contact
    )
    assert [r.model_dump() for r in contact.receipts] == [good]
    for bad in ("oops", {"kind": "site_page"}, 3):
        _set_contact_value(engine_catalog.settings, engine_catalog.verified, receipts=bad)
        dossier = CatalogStore(engine_catalog.settings).get_person_dossier(engine_catalog.verified)
        assert dossier.contact.receipts == []


def test_cost_estimate_comes_from_the_measured_research_minutes() -> None:
    from backend.catalog import _cost_estimates

    measured = _cost_estimates({"manual_minutes_total": 35.39, "attempted": 54})
    assert measured.keylessHybridPer1kAttemptsInr == 3277  # 35.39 / 54 min x 1,000 at INR 300/hr
    assert "Measured 0.66 min" in measured.notes
    # no measurement (or a broken one): the planning baseline, never a crash
    for raw in (None, {}, {"manual_minutes_total": 5, "attempted": 0}):
        assert _cost_estimates(raw).keylessHybridPer1kAttemptsInr == 6000
