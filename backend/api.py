"""Stateless FastAPI /api/v1 application, security guards, and SPA static serving."""

from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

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

logger = logging.getLogger("unqueued.api")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings.from_env()
    catalog = CatalogStore(cfg)
    embeddings = FastEmbedRuntime(cfg)
    ranker = RankerService(embeddings=embeddings)
    capture_svc = ApprovalCaptureService(cfg)

    application = FastAPI(
        title="unqueued. API",
        version="0.3.0",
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

        # Origin verification on POST mutations (no wildcard CORS)
        if request.method == "POST" and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin:
                norm_origin = origin.rstrip("/")
                host_hdr = request.headers.get("host", "").strip()
                same_origin_http = f"http://{host_hdr}" if host_hdr else ""
                same_origin_https = f"https://{host_hdr}" if host_hdr else ""
                allowed = set(cfg.allowed_origins) | {same_origin_http, same_origin_https}
                if norm_origin not in allowed:
                    err = AppError(
                        status_code=403,
                        code="ORIGIN_NOT_ALLOWED",
                        message="Cross-origin POST request rejected.",
                    )
                    return JSONResponse(status_code=403, content=err.to_payload(request_id))

            # Body size guard (<= 64 KB)
            content_len = request.headers.get("content-length")
            if content_len and content_len.isdigit() and int(content_len) > cfg.max_json_bytes:
                err = AppError(
                    status_code=413,
                    code="PAYLOAD_TOO_LARGE",
                    message=f"Request body exceeds maximum {cfg.max_json_bytes} bytes.",
                )
                return JSONResponse(status_code=413, content=err.to_payload(request_id))

            raw_body = await request.body()
            if len(raw_body) > cfg.max_json_bytes:
                err = AppError(
                    status_code=413,
                    code="PAYLOAD_TOO_LARGE",
                    message=f"Request body exceeds maximum {cfg.max_json_bytes} bytes.",
                )
                return JSONResponse(status_code=413, content=err.to_payload(request_id))

        response = await call_next(request)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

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
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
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
    for dist_candidate in (ROOT_DIR / "frontend" / "dist", ROOT_DIR / "web" / "dist"):
        index_html = dist_candidate / "index.html"
        if index_html.exists():
            assets_dir = dist_candidate / "assets"
            if assets_dir.exists():
                application.mount(
                    "/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets"
                )

            @application.get("/{full_path:path}", include_in_schema=False)
            def serve_spa(
                full_path: str,
                _dist_dir: Path = dist_candidate,
                _index: Path = index_html,
            ):
                if full_path.startswith("api/"):
                    raise AppError(
                        status_code=404,
                        code="ROUTE_NOT_FOUND",
                        message=f"Unknown API route '/{full_path}'.",
                    )
                candidate: Path = (_dist_dir / full_path).resolve()
                if (
                    full_path
                    and candidate.is_file()
                    and str(candidate).startswith(str(_dist_dir.resolve()))
                ):
                    return FileResponse(candidate)
                return FileResponse(_index)

            break

    return application


app = create_app()
