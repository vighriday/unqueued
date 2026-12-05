"""HMAC-SHA256 approval tokens and deterministic RFC 5322 .eml capture builder."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import format_datetime
from typing import Any

from backend.config import FIXED_CAPTURE_SENDER, FIXED_CAPTURE_SINK, Settings
from backend.errors import AppError
from backend.schemas import (
    CR_LF_RE,
    CaptureRequest,
    CaptureResponse,
    ClaimClause,
    DraftReviewRequest,
    DraftReviewResponse,
)


def canonicalize_body(body: str) -> str:
    return body.replace("\r\n", "\n").replace("\r", "\n").strip()


def compute_canonical_digest(
    *,
    draft_id: str,
    revision: int,
    profile_version: int,
    affiliation_id: str,
    catalog_release: str,
    subject: str,
    body: str,
    fixed_sink: str,
    claim_manifest: list[ClaimClause] | None = None,
) -> str:
    """Compute canonical SHA-256 digest over exact message content and bindings."""
    payload: dict[str, Any] = {
        "draftId": draft_id,
        "revision": revision,
        "profileVersion": profile_version,
        "affiliationId": affiliation_id,
        "catalogRelease": catalog_release,
        "subject": subject.strip(),
        "body": canonicalize_body(body),
        "fixedCaptureSink": fixed_sink,
    }
    if claim_manifest is not None:
        payload["claims"] = [
            {"id": c.clauseId, "status": c.status, "text": c.text} for c in claim_manifest
        ]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(token_part: str) -> bytes:
    pad = "=" * (-len(token_part) % 4)
    return base64.urlsafe_b64decode(token_part + pad)


class ApprovalCaptureService:
    """Stateless approval signer and idempotent .eml MIME capture builder."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def issue_approval(
        self,
        req: DraftReviewRequest,
        evaluated_claims: list[ClaimClause],
        claim_summary: Any,
        now: datetime | None = None,
    ) -> DraftReviewResponse:
        now_dt = (now or datetime.now(UTC)).replace(microsecond=0)
        expires_dt = now_dt + timedelta(seconds=self._settings.approval_ttl_seconds)
        issued_at = now_dt.isoformat().replace("+00:00", "Z")
        expires_at = expires_dt.isoformat().replace("+00:00", "Z")

        digest = compute_canonical_digest(
            draft_id=req.draftId,
            revision=req.revision,
            profile_version=req.profileVersion,
            affiliation_id=req.affiliationId,
            catalog_release=req.catalogRelease,
            subject=req.subject,
            body=req.body,
            fixed_sink=FIXED_CAPTURE_SINK,
        )

        token_claims = {
            "draftId": req.draftId,
            "revision": req.revision,
            "profileVersion": req.profileVersion,
            "affiliationId": req.affiliationId,
            "catalogRelease": req.catalogRelease,
            "canonicalDigest": digest,
            "fixedCaptureSink": FIXED_CAPTURE_SINK,
            "issuedAt": issued_at,
            "expiresAt": expires_at,
        }
        payload_bytes = json.dumps(
            token_claims, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")
        sig = hmac.new(self._settings.hmac_secret, payload_bytes, hashlib.sha256).digest()
        token = f"{_b64url_encode(payload_bytes)}.{_b64url_encode(sig)}"

        return DraftReviewResponse(
            draftId=req.draftId,
            revision=req.revision,
            canonicalDigest=digest,
            approvalToken=token,
            issuedAt=issued_at,
            expiresAt=expires_at,
            fixedCaptureSink=FIXED_CAPTURE_SINK,
            claimSummary=claim_summary,
            evaluatedClaims=evaluated_claims,
        )

    def verify_and_capture(
        self,
        req: CaptureRequest,
        active_catalog_release: str,
        now: datetime | None = None,
    ) -> CaptureResponse:
        """Verify HMAC token, expiry, release, and digest, then build deterministic .eml."""
        if req.catalogRelease != active_catalog_release:
            raise AppError(
                status_code=409,
                code="STALE_CATALOG_RELEASE",
                message="Catalog release changed since review; please re-review draft.",
            )

        if "." not in req.approvalToken:
            raise AppError(
                status_code=422,
                code="INVALID_APPROVAL_TOKEN",
                message="Malformed approval token.",
            )

        payload_b64, sig_b64 = req.approvalToken.split(".", 1)
        try:
            payload_bytes = _b64url_decode(payload_b64)
            provided_sig = _b64url_decode(sig_b64)
        except Exception as exc:
            raise AppError(
                status_code=422,
                code="INVALID_APPROVAL_TOKEN",
                message="Approval token encoding invalid.",
            ) from exc

        expected_sig = hmac.new(self._settings.hmac_secret, payload_bytes, hashlib.sha256).digest()
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise AppError(
                status_code=409,
                code="APPROVAL_TOKEN_INVALID",
                message="Approval signature mismatch (or server restarted); re-review draft.",
            )

        try:
            claims = json.loads(payload_bytes.decode("utf-8"))
        except Exception as exc:
            raise AppError(
                status_code=422,
                code="INVALID_APPROVAL_TOKEN",
                message="Approval token payload corrupted.",
            ) from exc

        now_dt = now or datetime.now(UTC)
        exp_raw = str(claims.get("expiresAt", ""))
        exp_dt = datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
        if now_dt > exp_dt:
            raise AppError(
                status_code=409,
                code="APPROVAL_EXPIRED",
                message="Approval token expired; re-review draft to mint a fresh token.",
            )

        if claims.get("fixedCaptureSink") != FIXED_CAPTURE_SINK:
            raise AppError(
                status_code=422,
                code="INVALID_CAPTURE_SINK",
                message="Approval destination mismatch.",
            )

        recomputed_digest = compute_canonical_digest(
            draft_id=req.draftId,
            revision=req.revision,
            profile_version=req.profileVersion,
            affiliation_id=req.affiliationId,
            catalog_release=req.catalogRelease,
            subject=req.subject,
            body=req.body,
            fixed_sink=FIXED_CAPTURE_SINK,
        )

        if (
            claims.get("canonicalDigest") != req.canonicalDigest
            or claims.get("canonicalDigest") != recomputed_digest
            or claims.get("revision") != req.revision
            or claims.get("draftId") != req.draftId
            or claims.get("affiliationId") != req.affiliationId
        ):
            raise AppError(
                status_code=409,
                code="STALE_REVISION_OR_DIGEST",
                message="Draft content or revision changed after approval; re-review required.",
            )

        # Final header injection safeguard before constructing EmailMessage
        for field_name, val in (
            ("subject", req.subject),
            ("affiliationId", req.affiliationId),
            ("catalogRelease", req.catalogRelease),
        ):
            if CR_LF_RE.search(val):
                raise AppError(
                    status_code=422,
                    code="HEADER_INJECTION_BLOCKED",
                    message=f"Header field '{field_name}' contains invalid control characters.",
                )

        issued_at = str(claims["issuedAt"])
        issued_dt = datetime.fromisoformat(issued_at.replace("Z", "+00:00"))
        capture_id = "cap_" + recomputed_digest[:16]
        message_id = f"<unqueued-{recomputed_digest[:24]}@example.invalid>"

        msg = EmailMessage()
        msg["From"] = f"Unqueued Draft Preview <{FIXED_CAPTURE_SENDER}>"
        msg["To"] = f"Capture Sink <{FIXED_CAPTURE_SINK}>"
        msg["Subject"] = req.subject.strip()
        msg["Date"] = format_datetime(issued_dt)
        msg["Message-ID"] = message_id
        msg["X-Unqueued-Intended-Affiliation"] = req.affiliationId
        msg["X-Unqueued-Catalog-Release"] = req.catalogRelease
        msg["X-Unqueued-Draft-Revision"] = str(req.revision)
        msg["X-Unqueued-Capture-ID"] = capture_id
        msg.set_content(canonicalize_body(req.body), charset="utf-8")

        mime_raw = msg.as_string().replace("\r\n", "\n").replace("\n", "\r\n")

        return CaptureResponse(
            captureId=capture_id,
            state="TEST_CAPTURED",
            capturedAt=issued_at,
            intendedAffiliationId=req.affiliationId,
            revision=req.revision,
            fixedCaptureSink=FIXED_CAPTURE_SINK,
            messageId=message_id,
            emlFilename=f"unqueued-{capture_id}-rev{req.revision}.eml",
            mime=mime_raw,
        )
