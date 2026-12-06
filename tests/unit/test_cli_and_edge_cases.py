"""CLI, hygiene negative checks, sparse-profile, concurrency-limit, and stale-release tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from backend.api import create_app
from backend.catalog import CatalogStore
from backend.config import ROOT_DIR, Settings
from backend.embeddings import FastEmbedRuntime
from backend.errors import AppError
from backend.ranker import RankerService
from backend.schemas import ConfirmedFacts, MatchesRequest, MatchFilters
from fastapi.testclient import TestClient
from scripts import check_repo_hygiene
from scripts.check_repo_hygiene import EMAIL_REGEX, FORBIDDEN_TEXT_PATTERNS
from scripts.eval_rank import run_evaluation
from scripts.import_catalog import main as import_catalog_main
from scripts.import_catalog import validate_seed_directory, write_manifest


def test_sparse_zero_feature_profile_returns_full_uncertainty_interval(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    ranker = RankerService(FastEmbedRuntime(isolated_settings))
    resp = ranker.rank(
        MatchesRequest(
            profileVersion=1,
            confirmedFacts=ConfirmedFacts(),
            filters=MatchFilters(limit=10),
        ),
        store.list_active_affiliations(),
        catalog_release=store.catalog_release(),
        force_lexical=True,
    )
    assert len(resp.results) == 10
    for item in resp.results:
        # Skills unknown, projects unknown, prefs unknown, common ground unknown; timing may be known
        assert 0.0 <= item.floor <= item.upper <= 100.0
        assert item.features.skillsAndRole.known is False
        assert item.features.projectRelevance.known is False
        assert item.features.preferences.known is False


def test_stale_catalog_release_returns_409_across_draft_and_review(
    api_client: TestClient,
) -> None:
    d_resp = api_client.post(
        "/api/v1/drafts",
        json={
            "affiliationId": "aff_bluecopa_satya_buddhavarapu",
            "profileVersion": 1,
            "catalogRelease": "rel_outdated_0000",
            "angle": "builder_proof_of_work",
            "candidateName": "Test Candidate",
            "confirmedFacts": {"skills": ["Python"]},
        },
    )
    assert d_resp.status_code == 409
    assert d_resp.json()["code"] == "STALE_CATALOG_RELEASE"

    r_resp = api_client.post(
        "/api/v1/drafts/review",
        json={
            "draftId": "drf_1",
            "revision": 1,
            "affiliationId": "aff_bluecopa_satya_buddhavarapu",
            "profileVersion": 1,
            "catalogRelease": "rel_outdated_0000",
            "subject": "Python note",
            "body": "Body text",
            "generatedClaimMap": [],
            "confirmedUserClauses": [],
            "confirmedFacts": {"skills": ["Python"]},
        },
    )
    assert r_resp.status_code == 409
    assert r_resp.json()["code"] == "STALE_CATALOG_RELEASE"


def test_embedding_concurrency_capacity_limit_raises_429() -> None:
    settings = Settings(max_concurrent_inferences=1, rank_mode="hybrid_semantic")
    runtime = FastEmbedRuntime(settings)
    # Swap lightweight fake model object so test stays fast & deterministic
    runtime._model = object()
    # Acquire the single semaphore slot externally to force 429 timeout
    assert runtime._semaphore.acquire(blocking=False)
    try:
        with pytest.raises(AppError) as exc_info:
            runtime.embed_texts(["test snippet"])
        assert exc_info.value.status_code == 429
        assert exc_info.value.code == "CAPACITY_EXCEEDED"
    finally:
        runtime._semaphore.release()


def test_import_catalog_cli_check_only_and_static_export(
    isolated_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed_copy = isolated_settings.catalog_manifest_path.parent
    monkeypatch.setenv("UNQUEUED_CATALOG_DB", str(isolated_settings.catalog_db_path))
    monkeypatch.setenv("UNQUEUED_CATALOG_MANIFEST", str(isolated_settings.catalog_manifest_path))
    rc = import_catalog_main(["--seed-dir", str(seed_copy), "--check-only", "--strict"])
    assert rc == 0

    static_out = tmp_path / "static-catalog.json"
    rc2 = import_catalog_main(["--seed-dir", str(seed_copy), "--export-static", str(static_out)])
    assert rc2 == 0
    assert static_out.exists()
    text = static_out.read_text(encoding="utf-8")
    assert "@" not in text
    parsed = json.loads(text)
    assert parsed["static_replay"] is True
    assert parsed["stats"]["counts"]["companies"] >= 25


def test_eval_rank_script_meets_precision_and_grounding_gates() -> None:
    settings = Settings.from_env()
    report = run_evaluation(settings)
    assert report["affiliation_count"] >= 20
    modes = report["ranking_modes"]
    # Regression floors at the measured levels (docs/eval): the 0.8 P@5 product target is
    # not yet met against independent labels, and the report says so rather than hiding it.
    tags_only = modes["exact_tag_only"]["mean_ndcg_at_5"]
    for name in ("lexical", "hybrid_semantic"):
        if "mean_ndcg_at_5" not in modes.get(name, {}):
            continue  # semantic mode skipped when the model is unavailable
        assert modes[name]["mean_precision_at_5"] >= 0.6, name
        assert modes[name]["mean_ndcg_at_5"] >= 0.7, name
        assert modes[name]["mean_ndcg_at_5"] > tags_only, f"{name} must beat tags-only ranking"
    assert all(case["passed"] for case in report["draft_grounding_audit"])


def test_hygiene_patterns_catch_forbidden_strings_and_emails() -> None:
    samples = {
        "internal_doc_path": "See " + "docs/" + "internal/notes.txt",
        "openai_like_key": "TOKEN=" + "sk-" + "1234567890abcdefghijklmnop",
        "internal_version_ref": "Built per " + "v3." + "0 draft",
    }
    for label, line in samples.items():
        matched = [lbl for lbl, pat in FORBIDDEN_TEXT_PATTERNS if pat.search(line)]
        assert label in matched
    assert EMAIL_REGEX.search("founder@startup.in") is not None


def _run_hygiene_in_temp_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]
) -> list[str]:
    monkeypatch.setattr(check_repo_hygiene, "ROOT", tmp_path)
    (tmp_path / "data" / "seed").mkdir(parents=True)
    (tmp_path / "data" / "seed" / "companies.csv").write_text(
        "id,name,canonical_domain\ncmp_acme,Acme,acme.in\n", encoding="utf-8"
    )
    for rel, body in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body, encoding="utf-8")
    return check_repo_hygiene.run_checks()


def test_hygiene_flags_catalog_domain_email_in_tracked_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors = _run_hygiene_in_temp_repo(
        tmp_path, monkeypatch, {"README.md": "Contact dev@acme.in for access.\n"}
    )
    joined = "\n".join(errors)
    assert "FOUNDER_EMAIL_LEAK" in joined
    assert "dev@acme.in" not in joined


def test_hygiene_flags_subdomain_of_catalog_domain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors = _run_hygiene_in_temp_repo(
        tmp_path, monkeypatch, {"notes.txt": "ops: lead@mail.acme.in\n"}
    )
    assert any("FOUNDER_EMAIL_LEAK" in err for err in errors)


def test_hygiene_allows_sink_domain_and_lookalike_domain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors = _run_hygiene_in_temp_repo(
        tmp_path,
        monkeypatch,
        {
            "README.md": "Sink: capture-sink@example.invalid\n",
            "docs/other.md": "Lookalike: someone@notacme.in\n",
        },
    )
    assert not [err for err in errors if "FOUNDER_EMAIL_LEAK" in err]


def test_catalog_domains_missing_file_returns_empty_set(tmp_path: Path) -> None:
    assert check_repo_hygiene.catalog_domains(tmp_path) == set()


def test_startup_app_factory_with_missing_db_returns_503(tmp_path: Path) -> None:
    bad_settings = Settings(
        catalog_db_path=tmp_path / "missing.db",
        catalog_manifest_path=tmp_path / "missing_manifest.json",
    )
    client = TestClient(create_app(bad_settings))
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["ready"] is False

    s = client.get("/api/v1/catalog/stats")
    assert s.status_code == 503
    assert s.json()["code"] == "CATALOG_UNAVAILABLE"


def test_write_manifest_is_idempotent_when_seed_hashes_unchanged(
    isolated_settings: Settings,
) -> None:
    seed_dir = isolated_settings.catalog_manifest_path.parent
    manifest_path = seed_dir / "catalog_manifest.json"
    before = manifest_path.read_text(encoding="utf-8")
    accepted, rejections = validate_seed_directory(seed_dir)
    release_id = write_manifest(seed_dir, accepted, rejections)
    after = manifest_path.read_text(encoding="utf-8")
    assert after == before
    assert release_id == json.loads(before)["release_id"]


def test_write_manifest_keeps_the_email_engine_summary_on_rebuild(
    isolated_settings: Settings,
) -> None:
    seed_dir = isolated_settings.catalog_manifest_path.parent
    manifest_path = seed_dir / "catalog_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["email_engine_summary"] = {"attempted": 54, "found": 7}
    manifest["importer_version"] = "0.0.0"  # a stale manifest: forces the rebuild path
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    accepted, rejections = validate_seed_directory(seed_dir)
    write_manifest(seed_dir, accepted, rejections)
    after = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert after["importer_version"] == "0.3.0"  # it did rebuild
    assert after["email_engine_summary"] == {"attempted": 54, "found": 7}
    assert after["contact_audit_summary"] == manifest["contact_audit_summary"]


def test_hero_atmosphere_css_preserves_dark_background_color() -> None:
    css = (ROOT_DIR / "frontend" / "src" / "index.css").read_text(encoding="utf-8")
    assert ".hero-atmosphere" in css
    block = css.split(".hero-atmosphere", 1)[1].split("}", 1)[0]
    assert "background-image:" in block
    assert "background:" not in block
