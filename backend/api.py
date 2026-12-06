"""Stateless FastAPI /api/v1 application, security guards, and SPA static serving."""

from __future__ import annotations

import logging
import mimetypes
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend import __version__
from backend.capture import ApprovalCaptureService
from backend.catalog import CatalogStore
from backend.config import ROOT_DIR, Settings
from backend.drafts import evaluate_draft_claims, generate_grounded_draft
from backend.embeddings import FastEmbedRuntime
from backend.errors import AppError, FieldErrorDetail
from backend.ranker import RankerService
from backend.schemas import (
    CaptureRequest,
    CaptureResponse,
    CatalogCompaniesResponse,
    CatalogStatsResponse,
    DraftRequest,
    DraftResponse,
    DraftReviewRequest,
    DraftReviewResponse,
    HealthResponse,
    MatchesRequest,
    MatchesResponse,
    PersonDossierResponse,
)

# Host MIME registries disagree (the Windows registry maps .mjs to text/plain), and browsers
# refuse to execute module scripts or workers served with a non-JavaScript type. Pin the types
# the built SPA relies on so the PDF.js worker loads on every platform.
for _ext, _type in (
    (".js", "text/javascript"),
    (".mjs", "text/javascript"),
    (".wasm", "application/wasm"),
):
    mimetypes.add_type(_type, _ext)

logger = logging.getLogger("unqueued.api")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

# Strict same-origin policy for the SPA and JSON API. Google Fonts is the only third-party
# origin; inline style attributes are required by React style props. The interactive
# OpenAPI pages load their own CDN assets, so they are exempt from the CSP header only.
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' https://fonts.gstatic.com data:",
        "img-src 'self' data: blob:",
        "connect-src 'self'",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)
CSP_EXEMPT_PATHS = ("/docs", "/redoc")


async def _guard_api_post(request: Request, cfg: Settings) -> AppError | None:
    """Reject cross-origin mutations (no wildcard CORS) and oversized JSON bodies."""
    origin = request.headers.get("origin")
    if origin:
        host_hdr = request.headers.get("host", "").strip()
        same_origin = {f"http://{host_hdr}", f"https://{host_hdr}"} if host_hdr else set()
        if origin.rstrip("/") not in set(cfg.allowed_origins) | same_origin:
            return AppError(
                status_code=403,
                code="ORIGIN_NOT_ALLOWED",
                message="Cross-origin POST request rejected.",
            )

    too_large = AppError(
        status_code=413,
        code="PAYLOAD_TOO_LARGE",
        message=f"Request body exceeds maximum {cfg.max_json_bytes} bytes.",
    )
    content_len = request.headers.get("content-length")
    if content_len and content_len.isdigit() and int(content_len) > cfg.max_json_bytes:
        return too_large
    # Chunked uploads carry no Content-Length, so the buffered body is measured as well.
    if len(await request.body()) > cfg.max_json_bytes:
        return too_large
    return None


def _apply_security_headers(path: str, headers: MutableHeaders) -> None:
    headers["X-Content-Type-Options"] = "nosniff"
    headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    headers["X-Frame-Options"] = "DENY"
    headers["Cross-Origin-Opener-Policy"] = "same-origin"
    headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    if not path.startswith(CSP_EXEMPT_PATHS):
        headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    if path.startswith("/api/"):
        headers.setdefault("Cache-Control", "no-store")
    elif path.startswith("/assets/"):
        # Vite emits content-hashed filenames, so assets are safe to cache indefinitely.
        headers["Cache-Control"] = "public, max-age=31536000, immutable"


def create_app(settings: Settings | None = None, spa_dist_dir: Path | None = None) -> FastAPI:
    """Build the API; serve the SPA from ``spa_dist_dir`` or the first built dist found."""
    cfg = settings or Settings.from_env()
    catalog = CatalogStore(cfg)
    embeddings = FastEmbedRuntime(cfg)
    ranker = RankerService(embeddings=embeddings)
    capture_svc = ApprovalCaptureService(cfg)

    application = FastAPI(
        title="unqueued. API",
        version=__version__,
        description="Stateless career-intelligence and grounded-outreach API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/api/v1/openapi.json",
    )

    application.state.settings = cfg
    application.state.catalog = catalog
    application.state.embeddings = embeddings
    application.state.ranker = ranker
    application.state.capture = capture_svc

    @application.middleware("http")
    async def security_and_logging_middleware(request: Request, call_next):
        request_id = f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id
        t0 = time.perf_counter()

        rejection: AppError | None = None
        if request.method == "POST" and request.url.path.startswith("/api/"):
            rejection = await _guard_api_post(request, cfg)

        if rejection is not None:
            response = JSONResponse(
                status_code=rejection.status_code, content=rejection.to_payload(request_id)
            )
        else:
            response = await call_next(request)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        _apply_security_headers(request.url.path, response.headers)

        logger.info(
            "request_id=%s method=%s path=%s status=%s latency_ms=%s release=%s",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
            catalog.catalog_release(),
        )
        return response

    @application.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:12]}")
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload(req_id))

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        req_id = getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:12]}")
        code = "ROUTE_NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}"
        err_obj = AppError(
            status_code=exc.status_code,
            code=code,
            message=str(exc.detail or "Request failed."),
        )
        return JSONResponse(status_code=exc.status_code, content=err_obj.to_payload(req_id))

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:12]}")
        fields = [
            FieldErrorDetail(
                field=".".join(str(part) for part in err.get("loc", [])),
                message=str(err.get("msg", "Invalid field")),
            )
            for err in exc.errors()
        ]
        err_obj = AppError(
            status_code=422,
            code="SCHEMA_VALIDATION_ERROR",
            message="Request payload failed strict schema validation.",
            field_errors=fields,
        )
        return JSONResponse(status_code=422, content=err_obj.to_payload(req_id))

    @application.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:12]}")
        logger.error("request_id=%s unhandled_error=%s", req_id, type(exc).__name__)
        err_obj = AppError(
            status_code=500,
            code="INTERNAL_ERROR",
            message="An internal error occurred while processing the request.",
        )
        return JSONResponse(status_code=500, content=err_obj.to_payload(req_id))

    @application.head("/api/v1/health", include_in_schema=False)
    def head_health() -> Response:
        # uptime monitors probe with HEAD by default; a 405 would read as "down"
        return Response(status_code=200)

    @application.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def get_health() -> HealthResponse:
        release = catalog.catalog_release()
        ready = catalog.is_ready()
        company_cnt, aff_cnt = catalog.counts_quick() if ready else (0, 0)
        sem_ready = embeddings.is_semantic_ready(release) if ready else False
        rank_mode = "hybrid_semantic" if sem_ready else "lexical"
        return HealthResponse(
            ready=ready,
            catalogRelease=release,
            semanticReady=sem_ready,
            rankMode=rank_mode,  # type: ignore[arg-type]
            modelVersion=embeddings.model_version,
            affiliationCount=aff_cnt,
            companyCount=company_cnt,
        )

    @application.get("/api/v1/catalog/stats", response_model=CatalogStatsResponse, tags=["catalog"])
    def get_catalog_stats() -> CatalogStatsResponse:
        return catalog.get_stats()

    @application.get(
        "/api/v1/catalog/companies", response_model=CatalogCompaniesResponse, tags=["catalog"]
    )
    def get_catalog_companies() -> CatalogCompaniesResponse:
        return catalog.list_companies()

    @application.get(
        "/api/v1/people/{affiliation_id}",
        response_model=PersonDossierResponse,
        tags=["catalog"],
    )
    def get_person_dossier(affiliation_id: str) -> PersonDossierResponse:
        return catalog.get_person_dossier(affiliation_id)

    @application.post("/api/v1/matches", response_model=MatchesResponse, tags=["matching"])
    def post_matches(req: MatchesRequest) -> MatchesResponse:
        release = catalog.catalog_release()
        affiliations = catalog.list_active_affiliations()
        return ranker.rank(req, affiliations, catalog_release=release)

    @application.post("/api/v1/drafts", response_model=DraftResponse, tags=["drafting"])
    def post_drafts(req: DraftRequest) -> DraftResponse:
        release = catalog.catalog_release()
        rec = catalog.get_affiliation(req.affiliationId)
        return generate_grounded_draft(req, rec, catalog_release=release)

    @application.post(
        "/api/v1/drafts/review", response_model=DraftReviewResponse, tags=["drafting"]
    )
    def post_draft_review(req: DraftReviewRequest) -> DraftReviewResponse:
        release = catalog.catalog_release()
        if req.catalogRelease != release:
            raise AppError(
                status_code=409,
                code="STALE_CATALOG_RELEASE",
                message=f"Review targets release '{req.catalogRelease}', active is '{release}'.",
            )
        rec = catalog.get_affiliation(req.affiliationId)
        evaluated, summary = evaluate_draft_claims(req, catalog, rec)
        if summary.unresolved > 0:
            unresolved_texts = [c.text for c in evaluated if c.status == "unresolved"]
            raise AppError(
                status_code=422,
                code="UNRESOLVED_CLAIMS",
                message=(
                    f"{summary.unresolved} edited clause(s) are not backed by catalog evidence. "
                    "Explicitly confirm each edited claim or revert to source-supported text."
                ),
                extra={
                    "claimSummary": summary.model_dump(),
                    "evaluatedClaims": [c.model_dump() for c in evaluated],
                    "unresolvedClauses": unresolved_texts,
                },
            )
        return capture_svc.issue_approval(req, evaluated, summary)

    @application.post("/api/v1/capture", response_model=CaptureResponse, tags=["capture"])
    def post_capture(req: CaptureRequest) -> CaptureResponse:
        release = catalog.catalog_release()
        return capture_svc.verify_and_capture(req, active_catalog_release=release)

    # Mount built SPA if present (frontend/dist or web/dist)
    dist_dir = spa_dist_dir.resolve() if spa_dist_dir is not None else _locate_spa_dist()
    if dist_dir is not None:
        _mount_spa(application, dist_dir)

    return application


def _locate_spa_dist() -> Path | None:
    for candidate in (ROOT_DIR / "frontend" / "dist", ROOT_DIR / "web" / "dist"):
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    return None


def _mount_spa(application: FastAPI, dist_dir: Path) -> None:
    """Serve the built SPA with an index.html fallback for client-side routes.

    The dist directory and index file are bound through this closure, never through
    handler parameters: FastAPI exposes extra handler parameters as query parameters,
    which would let a caller redirect file serving outside the build directory.
    """
    index_html = dist_dir / "index.html"
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets")

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise AppError(
                status_code=404,
                code="ROUTE_NOT_FOUND",
                message=f"Unknown API route '/{full_path}'.",
            )
        if full_path:
            candidate = (dist_dir / full_path).resolve()
            if candidate.is_relative_to(dist_dir) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index_html, headers={"Cache-Control": "no-cache"})


app = create_app()
