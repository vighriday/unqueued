"""Full HTTP end-to-end tests from health and stats through capture replay."""

from __future__ import annotations

import json

from backend.config import FIXED_CAPTURE_SINK, ROOT_DIR
from fastapi.testclient import TestClient


def test_full_e2e_user_journey_against_real_semantic_catalog(
    live_semantic_client: TestClient,
) -> None:
    # 1. Health check
    h_resp = live_semantic_client.get("/api/v1/health")
    assert h_resp.status_code == 200
    health = h_resp.json()
    assert health["ready"] is True
    assert health["semanticReady"] is True
    assert health["rankMode"] == "hybrid_semantic"
    assert health["companyCount"] >= 25
    assert health["affiliationCount"] >= 35
    release = health["catalogRelease"]

    # 2. Catalog stats
    s_resp = live_semantic_client.get("/api/v1/catalog/stats")
    assert s_resp.status_code == 200
    stats = s_resp.json()
    assert stats["catalogRelease"] == release
    assert stats["diversityMetrics"]["nonBengaluruCompanyShare"] >= 0.5
    assert stats["diversityMetrics"]["nonYcCompanyShare"] >= 0.5
    assert stats["contactAuditSummary"]["attempted"] >= 15

    # 3. Match ranking
    confirmed_facts = {
        "skills": ["Python", "FastAPI", "PostgreSQL", "SQL"],
        "projects": [
            {
                "id": "prj_finops",
                "title": "Financial Ledger Reconciliation Pipeline",
                "summary": "Built a Python and PostgreSQL pipeline automating multi-bank reconciliation workflows.",
            }
        ],
        "institutions": [],
        "pastEmployers": [],
        "interests": ["finops", "data engineering"],
        "targetRoles": ["Backend Engineer"],
    }
    m_resp = live_semantic_client.post(
        "/api/v1/matches",
        json={
            "profileVersion": 1,
            "confirmedFacts": confirmed_facts,
            "preferences": {
                "sector": {"value": "Fintech", "hard": False},
                "locationOrRemote": {"value": "Hyderabad", "hard": False},
            },
            "filters": {"limit": 10},
        },
    )
    assert m_resp.status_code == 200
    matches = m_resp.json()
    assert matches["mode"] == "hybrid_semantic"
    assert len(matches["results"]) == 10
    top_hit = matches["results"][0]
    aff_id = top_hit["affiliationId"]

    # 4. Person dossier (zero email leakage)
    p_resp = live_semantic_client.get(f"/api/v1/people/{aff_id}")
    assert p_resp.status_code == 200
    dossier = p_resp.json()
    assert dossier["affiliationId"] == aff_id
    assert "@" not in json.dumps(dossier)
    assert len(dossier["evidence"]) >= 1

    # 5. Draft generation
    d_resp = live_semantic_client.post(
        "/api/v1/drafts",
        json={
            "affiliationId": aff_id,
            "profileVersion": 1,
            "catalogRelease": release,
            "angle": "builder_proof_of_work",
            "candidateName": "Aarav Mehta",
            "confirmedFacts": confirmed_facts,
        },
    )
    assert d_resp.status_code == 200
    draft = d_resp.json()
    assert draft["wordCount"] > 50

    # 6. Edit triggers 422 UNRESOLVED_CLAIMS until confirmed
    edited_clause = "I built a Kafka stream processor handling 100k messages/sec."
    edited_body = draft["body"] + "\n\n" + edited_clause
    r_bad = live_semantic_client.post(
        "/api/v1/drafts/review",
        json={
            "draftId": draft["draftId"],
            "revision": 2,
            "affiliationId": aff_id,
            "profileVersion": 1,
            "catalogRelease": release,
            "subject": draft["subject"],
            "body": edited_body,
            "generatedClaimMap": draft["claimMap"],
            "confirmedUserClauses": [],
            "confirmedFacts": confirmed_facts,
        },
    )
    assert r_bad.status_code == 422
    assert r_bad.json()["code"] == "UNRESOLVED_CLAIMS"

    # Confirm user-authored clause -> review passes and mints HMAC token
    r_ok = live_semantic_client.post(
        "/api/v1/drafts/review",
        json={
            "draftId": draft["draftId"],
            "revision": 2,
            "affiliationId": aff_id,
            "profileVersion": 1,
            "catalogRelease": release,
            "subject": draft["subject"],
            "body": edited_body,
            "generatedClaimMap": draft["claimMap"],
            "confirmedUserClauses": [edited_clause],
            "confirmedFacts": confirmed_facts,
        },
    )
    assert r_ok.status_code == 200
    review = r_ok.json()
    assert review["fixedCaptureSink"] == FIXED_CAPTURE_SINK
    assert review["claimSummary"]["userConfirmed"] == 1
    assert review["claimSummary"]["unresolved"] == 0

    # 7. Capture test email & verify exact idempotent replay
    cap_payload = {
        "draftId": draft["draftId"],
        "revision": 2,
        "affiliationId": aff_id,
        "profileVersion": 1,
        "catalogRelease": release,
        "subject": draft["subject"],
        "body": edited_body,
        "canonicalDigest": review["canonicalDigest"],
        "approvalToken": review["approvalToken"],
    }
    c1 = live_semantic_client.post("/api/v1/capture", json=cap_payload)
    c2 = live_semantic_client.post("/api/v1/capture", json=cap_payload)
    assert c1.status_code == 200
    assert c2.status_code == 200
    assert c1.json() == c2.json()
    assert c1.json()["state"] == "TEST_CAPTURED"
    assert c1.json()["fixedCaptureSink"] == FIXED_CAPTURE_SINK


def test_exported_openapi_matches_live_app(live_semantic_client: TestClient) -> None:
    exported = json.loads((ROOT_DIR / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))
    live = live_semantic_client.get("/api/v1/openapi.json").json()
    # Full-document parity: any schema change must ship with scripts/export_openapi.py output.
    assert exported == live


def test_spa_served_when_built_and_unknown_api_returns_404(
    live_semantic_client: TestClient,
) -> None:
    dist_dir = ROOT_DIR / "frontend" / "dist"
    dist_index = dist_dir / "index.html"
    if dist_index.exists():
        root_resp = live_semantic_client.get("/")
        assert root_resp.status_code == 200
        assert "<!DOCTYPE html>" in root_resp.text

        discover_resp = live_semantic_client.get("/discover")
        assert discover_resp.status_code == 200
        assert "<!DOCTYPE html>" in discover_resp.text

        static_cat = live_semantic_client.get("/static-catalog.json")
        if (dist_dir / "static-catalog.json").exists():
            assert static_cat.status_code == 200
            assert "@" not in static_cat.text

        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            js_assets = list(assets_dir.glob("index-*.js"))
            if js_assets:
                asset_resp = live_semantic_client.get(f"/assets/{js_assets[0].name}")
                assert asset_resp.status_code == 200

    bad_api = live_semantic_client.get("/api/v1/does-not-exist")
    assert bad_api.status_code == 404
    assert bad_api.json()["code"] == "ROUTE_NOT_FOUND"


def test_catalog_companies_endpoint_groups_founders_and_hubs(api_client: TestClient) -> None:
    resp = api_client.get("/api/v1/catalog/companies")
    assert resp.status_code == 200
    body = resp.json()
    companies = body["companies"]
    stats = api_client.get("/api/v1/catalog/stats").json()
    assert len(companies) == stats["counts"]["companies"]
    assert sum(len(c["founders"]) for c in companies) == stats["counts"]["affiliations"]
    assert [c["name"].lower() for c in companies] == sorted(c["name"].lower() for c in companies)
    hubs = {c["city"]: c["hub"] for c in companies}
    assert hubs.get("Gurugram", "Delhi NCR") == "Delhi NCR"
    assert hubs.get("Noida", "Delhi NCR") == "Delhi NCR"
    for company in companies:
        for listing in company["discovery"]:
            assert listing["sourceFamily"] in {"vc_portfolio", "yc_directory"}
            assert listing["sourceUrl"].startswith("https://")
    assert "@" not in resp.text
