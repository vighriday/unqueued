"""HTTP security boundary, origin, size limit, extra-forbid, and log privacy tests."""

from __future__ import annotations

import logging

from fastapi.testclient import TestClient


def test_cross_origin_post_rejected(api_client: TestClient) -> None:
    resp = api_client.post(
        "/api/v1/matches",
        headers={"Origin": "https://untrusted-site.example"},
        json={"profileVersion": 1, "confirmedFacts": {"skills": ["Python"]}},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "ORIGIN_NOT_ALLOWED"


def test_json_payload_over_64kb_rejected_with_413(api_client: TestClient) -> None:
    huge_summary = "x" * 70_000
    resp = api_client.post(
        "/api/v1/matches",
        json={
            "profileVersion": 1,
            "confirmedFacts": {
                "skills": ["Python"],
                "projects": [{"id": "p1", "title": "Huge", "summary": huge_summary}],
            },
        },
    )
    assert resp.status_code == 413
    assert resp.json()["code"] == "PAYLOAD_TOO_LARGE"


def test_extra_forbid_blocks_unknown_fields_and_recipient_override(api_client: TestClient) -> None:
    resp = api_client.post(
        "/api/v1/capture",
        json={
            "draftId": "drf_1",
            "revision": 1,
            "affiliationId": "aff_bluecopa_satya_buddhavarapu",
            "profileVersion": 1,
            "catalogRelease": "rel_1",
            "subject": "Hello",
            "body": "Body text",
            "canonicalDigest": "a" * 64,
            "approvalToken": "t" * 32,
            "recipient": "founder@realstartup.com",
        },
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "SCHEMA_VALIDATION_ERROR"


def test_logs_omit_candidate_projects_and_draft_text(
    api_client: TestClient, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="unqueued.api")
    secret_marker = "SECRET_UNIQUE_CANDIDATE_PROJECT_STRING_9981"
    resp = api_client.post(
        "/api/v1/matches",
        json={
            "profileVersion": 1,
            "confirmedFacts": {
                "skills": ["Python"],
                "projects": [
                    {"id": "p1", "title": "Private", "summary": secret_marker}
                ],
            },
        },
    )
    assert resp.status_code == 200
    combined_logs = "\n".join(r.getMessage() for r in caplog.records)
    assert secret_marker not in combined_logs


def test_unknown_person_returns_404_error_envelope(api_client: TestClient) -> None:
    resp = api_client.get("/api/v1/people/aff_nonexistent_123")
    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == "AFFILIATION_NOT_FOUND"
    assert "requestId" in body
