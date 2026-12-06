"""Capture approval HMAC signing, concurrency, header injection, self-test, and cost waterfall tests."""

from __future__ import annotations

import concurrent.futures
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from backend.capture import ApprovalCaptureService
from backend.config import FIXED_CAPTURE_SINK, Settings
from backend.errors import AppError
from backend.schemas import (
    CaptureRequest,
    ClaimClause,
    ClaimSummaryCounts,
    ConfirmedFacts,
    DraftReviewRequest,
)
from pydantic import ValidationError
from scripts.audit_contacts import compute_waterfall_metrics
from scripts.self_test import prepare_self_test_message


def _sample_review_req(release: str) -> DraftReviewRequest:
    return DraftReviewRequest(
        draftId="drf_abc123",
        revision=1,
        affiliationId="aff_bluecopa_satya_buddhavarapu",
        profileVersion=1,
        catalogRelease=release,
        subject="FastAPI retrieval work for Bluecopa",
        body="Hi Satya,\n\nI saw Bluecopa's engineering note and built a Python ledger pipeline.\n\nBest,\nAarav",
        generatedClaimMap=[
            ClaimClause(
                clauseId="cl_1",
                citation="[1]",
                text="I saw Bluecopa's engineering note and built a Python ledger pipeline.",
                status="source_supported",
                evidenceIds=[],
                candidateFactIds=[],
            )
        ],
        confirmedUserClauses=[],
        confirmedFacts=ConfirmedFacts(skills=["Python"]),
    )


def test_idempotent_concurrent_capture_and_fixed_sink(isolated_settings: Settings) -> None:
    svc = ApprovalCaptureService(isolated_settings)
    release = "rel_test_1"
    rev_req = _sample_review_req(release)
    now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=UTC)
    approval = svc.issue_approval(
        rev_req,
        rev_req.generatedClaimMap,
        ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0),
        now=now,
    )
    assert approval.fixedCaptureSink == FIXED_CAPTURE_SINK

    cap_req = CaptureRequest(
        draftId=rev_req.draftId,
        revision=rev_req.revision,
        affiliationId=rev_req.affiliationId,
        profileVersion=rev_req.profileVersion,
        catalogRelease=release,
        subject=rev_req.subject,
        body=rev_req.body,
        canonicalDigest=approval.canonicalDigest,
        approvalToken=approval.approvalToken,
    )

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        results = list(
            pool.map(lambda _: svc.verify_and_capture(cap_req, release, now=now), range(40))
        )

    first = results[0]
    assert first.state == "TEST_CAPTURED"
    assert first.fixedCaptureSink == FIXED_CAPTURE_SINK
    assert f"To: Capture Sink <{FIXED_CAPTURE_SINK}>" in first.mime
    assert all(r.captureId == first.captureId and r.messageId == first.messageId for r in results)


def test_edited_body_or_expired_or_restarted_secret_rejected(isolated_settings: Settings) -> None:
    svc = ApprovalCaptureService(isolated_settings)
    release = "rel_test_1"
    rev_req = _sample_review_req(release)
    now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=UTC)
    approval = svc.issue_approval(
        rev_req,
        rev_req.generatedClaimMap,
        ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0),
        now=now,
    )

    # Edited body after approval -> 409 STALE_REVISION_OR_DIGEST
    edited_cap = CaptureRequest(
        draftId=rev_req.draftId,
        revision=rev_req.revision,
        affiliationId=rev_req.affiliationId,
        profileVersion=rev_req.profileVersion,
        catalogRelease=release,
        subject=rev_req.subject,
        body=rev_req.body + " Extra unapproved sentence.",
        canonicalDigest=approval.canonicalDigest,
        approvalToken=approval.approvalToken,
    )
    with pytest.raises(AppError) as exc1:
        svc.verify_and_capture(edited_cap, release, now=now)
    assert exc1.value.code == "STALE_REVISION_OR_DIGEST"

    # Expired approval token -> 409 APPROVAL_EXPIRED
    valid_cap = CaptureRequest(
        draftId=rev_req.draftId,
        revision=rev_req.revision,
        affiliationId=rev_req.affiliationId,
        profileVersion=rev_req.profileVersion,
        catalogRelease=release,
        subject=rev_req.subject,
        body=rev_req.body,
        canonicalDigest=approval.canonicalDigest,
        approvalToken=approval.approvalToken,
    )
    with pytest.raises(AppError) as exc2:
        svc.verify_and_capture(valid_cap, release, now=now + timedelta(minutes=20))
    assert exc2.value.code == "APPROVAL_EXPIRED"

    # Simulated server restart (new startup secret) invalidates token
    restarted_svc = ApprovalCaptureService(Settings())
    with pytest.raises(AppError) as exc3:
        restarted_svc.verify_and_capture(valid_cap, release, now=now)
    assert exc3.value.code == "APPROVAL_TOKEN_INVALID"


@pytest.mark.parametrize(
    "bad_subject",
    [
        "Inject\r\nBcc: victim@example.com",
        "Inject\nCc: attacker@example.com",
        "RE: Fake reply thread",
        "FWD: Fake forward thread",
    ],
)
def test_header_newline_and_misleading_prefix_rejected(bad_subject: str) -> None:
    with pytest.raises(ValidationError):
        CaptureRequest(
            draftId="drf_1",
            revision=1,
            affiliationId="aff_1",
            profileVersion=1,
            catalogRelease="rel_1",
            subject=bad_subject,
            body="Clean body",
            canonicalDigest="a" * 64,
            approvalToken="token_placeholder_long_enough",
        )


def test_capture_forbids_recipient_cc_bcc_attachments() -> None:
    base = {
        "draftId": "drf_1",
        "revision": 1,
        "affiliationId": "aff_1",
        "profileVersion": 1,
        "catalogRelease": "rel_1",
        "subject": "Valid subject",
        "body": "Valid body",
        "canonicalDigest": "a" * 64,
        "approvalToken": "token_placeholder_long_enough",
    }
    for forbidden_key in ("recipient", "to", "cc", "bcc", "attachments"):
        payload = {**base, forbidden_key: "real-founder@company.com"}
        with pytest.raises(ValidationError):
            CaptureRequest(**payload)


def test_self_test_cli_rewrites_only_to_own_mailbox(
    isolated_settings: Settings, tmp_path: Path
) -> None:
    svc = ApprovalCaptureService(isolated_settings)
    rev_req = _sample_review_req("rel_1")
    approval = svc.issue_approval(
        rev_req,
        rev_req.generatedClaimMap,
        ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0),
    )
    cap = svc.verify_and_capture(
        CaptureRequest(
            draftId=rev_req.draftId,
            revision=rev_req.revision,
            affiliationId=rev_req.affiliationId,
            profileVersion=rev_req.profileVersion,
            catalogRelease="rel_1",
            subject=rev_req.subject,
            body=rev_req.body,
            canonicalDigest=approval.canonicalDigest,
            approvalToken=approval.approvalToken,
        ),
        "rel_1",
    )
    eml_path = tmp_path / cap.emlFilename
    eml_path.write_bytes(cap.mime.encode("utf-8"))

    msg, addr, intended = prepare_self_test_message(eml_path, "operator@example.com")
    assert addr == "operator@example.com"
    assert msg["From"] == "operator@example.com"
    assert msg["To"] == "operator@example.com"
    assert intended == rev_req.affiliationId

    with pytest.raises(ValueError):
        prepare_self_test_message(eml_path, "sink@example.invalid")


def test_contact_cost_waterfall_retains_misses_and_handles_zero_yield() -> None:
    rows = [
        {"category": "published_named", "dns_status": "valid_mx", "minutes": 1.2, "cash_inr": 0.0}
        for _ in range(350)
    ] + [
        {"category": "unresolved", "dns_status": "valid_mx", "minutes": 1.2, "cash_inr": 0.0}
        for _ in range(650)
    ]
    res = compute_waterfall_metrics(rows)
    assert res["attempted"] == 1000
    assert res["published_named"] == 350
    assert res["attempts_for_1k_named"] == 2858
    assert res["cost_per_1k_named_inr"] == 17148.0

    # Zero named yield -> N/A (None), never INR 0 per named result
    zero_res = compute_waterfall_metrics(
        [{"category": "unresolved", "dns_status": "valid_mx", "minutes": 1.2, "cash_inr": 0.0}]
    )
    assert zero_res["cost_per_1k_named_inr"] is None


def test_canonical_digest_binds_claim_manifest_and_approval_window(
    isolated_settings: Settings,
) -> None:
    svc = ApprovalCaptureService(isolated_settings)
    rev_req = _sample_review_req("rel_bind")
    now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=UTC)
    summary = ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0)
    base = svc.issue_approval(rev_req, rev_req.generatedClaimMap, summary, now=now)

    relabeled = [
        c.model_copy(update={"status": "user_confirmed"}) for c in rev_req.generatedClaimMap
    ]
    other_manifest = svc.issue_approval(rev_req, relabeled, summary, now=now)
    later_window = svc.issue_approval(
        rev_req, rev_req.generatedClaimMap, summary, now=now + timedelta(seconds=1)
    )
    assert (
        len({base.canonicalDigest, other_manifest.canonicalDigest, later_window.canonicalDigest})
        == 3
    )

    # Each approval still captures, and replaying one approval stays idempotent.
    def capture(approval):
        return svc.verify_and_capture(
            CaptureRequest(
                draftId=rev_req.draftId,
                revision=rev_req.revision,
                affiliationId=rev_req.affiliationId,
                profileVersion=rev_req.profileVersion,
                catalogRelease="rel_bind",
                subject=rev_req.subject,
                body=rev_req.body,
                canonicalDigest=approval.canonicalDigest,
                approvalToken=approval.approvalToken,
            ),
            "rel_bind",
            now=now,
        )

    assert capture(base).captureId == capture(base).captureId
    assert capture(base).captureId != capture(other_manifest).captureId


def test_profile_version_mismatch_is_rejected(isolated_settings: Settings) -> None:
    svc = ApprovalCaptureService(isolated_settings)
    rev_req = _sample_review_req("rel_pv")
    approval = svc.issue_approval(
        rev_req,
        rev_req.generatedClaimMap,
        ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0),
    )
    with pytest.raises(AppError) as exc_info:
        svc.verify_and_capture(
            CaptureRequest(
                draftId=rev_req.draftId,
                revision=rev_req.revision,
                affiliationId=rev_req.affiliationId,
                profileVersion=rev_req.profileVersion + 1,
                catalogRelease="rel_pv",
                subject=rev_req.subject,
                body=rev_req.body,
                canonicalDigest=approval.canonicalDigest,
                approvalToken=approval.approvalToken,
            ),
            "rel_pv",
        )
    assert exc_info.value.code == "STALE_REVISION_OR_DIGEST"


def test_captured_email_omits_citation_markers_but_digest_binds_reviewed_text(
    isolated_settings: Settings,
) -> None:
    from backend.capture import email_body_text

    assert email_body_text("Hiring for roles [1]. I built it [2].\n\nBest,\nA") == (
        "Hiring for roles. I built it.\n\nBest,\nA"
    )
    assert email_body_text("It overlaps with your stack [1][2].") == "It overlaps with your stack."
    svc = ApprovalCaptureService(isolated_settings)
    rev_req = _sample_review_req("rel_cite").model_copy(
        update={
            "body": "Hi Satya,\n\nBluecopa is hiring for engineering roles [1].\n\nBest,\nAarav"
        }
    )
    approval = svc.issue_approval(
        rev_req, [], ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0)
    )
    cap = svc.verify_and_capture(
        CaptureRequest(
            draftId=rev_req.draftId,
            revision=rev_req.revision,
            affiliationId=rev_req.affiliationId,
            profileVersion=rev_req.profileVersion,
            catalogRelease="rel_cite",
            subject=rev_req.subject,
            body=rev_req.body,
            canonicalDigest=approval.canonicalDigest,
            approvalToken=approval.approvalToken,
        ),
        "rel_cite",
    )
    assert "[1]" not in cap.mime
    assert "hiring for engineering roles." in cap.mime
