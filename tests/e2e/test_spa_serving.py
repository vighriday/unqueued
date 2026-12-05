"""SPA static serving containment, cache policy, and response security headers."""

from __future__ import annotations

from pathlib import Path

import pytest
from backend.api import create_app
from backend.config import Settings
from fastapi.testclient import TestClient

INDEX_MARKER = "<!doctype html><title>spa-index-marker</title>"


@pytest.fixture()
def spa_client(isolated_settings: Settings, tmp_path: Path) -> tuple[TestClient, Path]:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_MARKER, encoding="utf-8")
    (dist / "assets" / "app-abc123.js").write_text("console.log('ok');", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    secret = tmp_path / "outside-secret.txt"
    secret.write_text("TOP-SECRET-OUTSIDE-DIST", encoding="utf-8")
    return TestClient(create_app(isolated_settings, spa_dist_dir=dist)), secret


def test_client_routes_fall_back_to_index(spa_client: tuple[TestClient, Path]) -> None:
    client, _ = spa_client
    for path in ("/", "/discover", "/drafts/aff_x/review"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert "spa-index-marker" in resp.text
        assert resp.headers["cache-control"] == "no-cache"


def test_real_dist_files_are_served(spa_client: tuple[TestClient, Path]) -> None:
    client, _ = spa_client
    assert client.get("/favicon.svg").text == "<svg/>"
    asset = client.get("/assets/app-abc123.js")
    assert asset.status_code == 200
    assert "immutable" in asset.headers["cache-control"]


@pytest.mark.parametrize(
    "params",
    [
        {"_index": "{secret}"},
        {"_dist_dir": "{secret_dir}"},
        {"_dist_dir": "{secret_dir}", "_index": "{secret}"},
    ],
)
def test_query_parameters_cannot_redirect_file_serving(
    spa_client: tuple[TestClient, Path], params: dict[str, str]
) -> None:
    client, secret = spa_client
    resolved = {
        k: v.format(secret=str(secret), secret_dir=str(secret.parent)) for k, v in params.items()
    }
    resp = client.get(f"/{secret.name}", params=resolved)
    assert "TOP-SECRET-OUTSIDE-DIST" not in resp.text
    assert "spa-index-marker" in resp.text


def test_path_traversal_stays_inside_dist(spa_client: tuple[TestClient, Path]) -> None:
    client, secret = spa_client
    for path in (f"/../{secret.name}", f"/%2e%2e/{secret.name}", f"/assets/../../{secret.name}"):
        resp = client.get(path)
        assert "TOP-SECRET-OUTSIDE-DIST" not in resp.text


def test_module_scripts_are_served_with_javascript_mime(
    isolated_settings: Settings, tmp_path: Path
) -> None:
    dist = tmp_path / "dist_mjs"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_MARKER, encoding="utf-8")
    (dist / "assets" / "pdf.worker.min-x1.mjs").write_text("export {};", encoding="utf-8")
    (dist / "assets" / "app-x1.js").write_text("export {};", encoding="utf-8")
    client = TestClient(create_app(isolated_settings, spa_dist_dir=dist))
    for name in ("pdf.worker.min-x1.mjs", "app-x1.js"):
        content_type = client.get(f"/assets/{name}").headers["content-type"]
        assert content_type.startswith("text/javascript"), (name, content_type)


def test_unknown_api_route_returns_json_envelope(spa_client: tuple[TestClient, Path]) -> None:
    client, _ = spa_client
    resp = client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["code"] == "ROUTE_NOT_FOUND"


def test_security_headers_on_spa_and_api(spa_client: tuple[TestClient, Path]) -> None:
    client, _ = spa_client
    for path in ("/", "/api/v1/health"):
        headers = client.get(path).headers
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        csp = headers["content-security-policy"]
        assert "default-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "script-src 'self'" in csp and "unsafe-eval" not in csp
    assert client.get("/api/v1/health").headers["cache-control"] == "no-store"


def test_rejected_mutations_still_carry_security_headers(
    spa_client: tuple[TestClient, Path],
) -> None:
    client, _ = spa_client
    resp = client.post(
        "/api/v1/matches",
        headers={"Origin": "https://evil.example"},
        json={"profileVersion": 1, "confirmedFacts": {}},
    )
    assert resp.status_code == 403
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["x-request-id"].startswith("req_")
