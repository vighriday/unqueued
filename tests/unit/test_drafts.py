"""Grounded 3-angle draft planner, edit-diff claim meter, and stale evidence checks."""

from __future__ import annotations

import sqlite3

import pytest
from backend.catalog import CatalogStore
from backend.config import Settings
from backend.drafts import evaluate_draft_claims, generate_grounded_draft
from backend.errors import AppError
from backend.schemas import CandidateProject, ConfirmedFacts, DraftRequest, DraftReviewRequest


@pytest.mark.parametrize("angle", ["builder_proof_of_work", "product_insight", "direct_role_ask"])
def test_all_three_angles_render_grounded_clauses(
    isolated_settings: Settings, angle: str
) -> None:
    store = CatalogStore(isolated_settings)
    rec = store.list_active_affiliations()[0]
    release = store.catalog_release()
    facts = ConfirmedFacts(
        skills=["Python", "FastAPI", "PostgreSQL"],
        projects=[
            CandidateProject(
                id="prj_1",
                title="Ledger Diff Service",
                summary="Built a deterministic transaction reconciliation engine in Python and FastAPI.",
            )
        ],
        interests=["finops"],
    )
    dreq = DraftRequest(
        affiliationId=rec.affiliation_id,
        profileVersion=1,
        catalogRelease=release,
        angle=angle,  # type: ignore[arg-type]
        candidateName="Aarav Mehta",
        confirmedFacts=facts,
    )
    draft = generate_grounded_draft(dreq, rec, catalog_release=release)
    assert len(draft.subject) <= 70
    assert not draft.subject.lower().startswith(("re:", "fwd:"))
    assert 55 <= draft.wordCount <= 160
    assert len(draft.claimMap) >= 2
    assert all(c.status == "source_supported" for c in draft.claimMap)


def test_no_common_ground_never_fabricates_shared_school(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    rec = store.list_active_affiliations()[0]
    release = store.catalog_release()
    facts = ConfirmedFacts(
        skills=["Python"],
        projects=[],
        institutions=["Unique Unmatched University"],
        pastEmployers=["Unique Unmatched Corp"],
        interests=[],
    )
    draft = generate_grounded_draft(
        DraftRequest(
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            angle="builder_proof_of_work",
            candidateName="Aarav Mehta",
            confirmedFacts=facts,
        ),
        rec,
        catalog_release=release,
    )
    assert "Unique Unmatched" not in draft.body
    assert any("No verified shared" in w for w in draft.warnings)


def test_conservative_edit_diff_flags_unresolved_and_distinguishes_user_confirmed(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    rec = store.list_active_affiliations()[0]
    release = store.catalog_release()
    facts = ConfirmedFacts(skills=["Python", "FastAPI"])
    draft = generate_grounded_draft(
        DraftRequest(
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            angle="product_insight",
            candidateName="Aarav Mehta",
            confirmedFacts=facts,
        ),
        rec,
        catalog_release=release,
    )

    edited_clause = "I scaled a distributed message broker to 500k events per second."
    edited_body = draft.body + "\n\n" + edited_clause

    # Without explicit user confirmation, new claim is unresolved
    eval_unconfirmed, summary_unconfirmed = evaluate_draft_claims(
        DraftReviewRequest(
            draftId=draft.draftId,
            revision=2,
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            subject=draft.subject,
            body=edited_body,
            generatedClaimMap=draft.claimMap,
            confirmedUserClauses=[],
            confirmedFacts=facts,
        ),
        store,
        rec,
    )
    assert summary_unconfirmed.unresolved == 1
    assert any(c.status == "unresolved" and "500k" in c.text for c in eval_unconfirmed)

    # With explicit user confirmation, labeled user_confirmed (distinct from source_supported)
    eval_confirmed, summary_confirmed = evaluate_draft_claims(
        DraftReviewRequest(
            draftId=draft.draftId,
            revision=3,
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            subject=draft.subject,
            body=edited_body,
            generatedClaimMap=draft.claimMap,
            confirmedUserClauses=[edited_clause],
            confirmedFacts=facts,
        ),
        store,
        rec,
    )
    assert summary_confirmed.unresolved == 0
    assert summary_confirmed.userConfirmed == 1
    assert any(c.status == "user_confirmed" and "500k" in c.text for c in eval_confirmed)


def test_revoked_evidence_blocks_review(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    rec = store.list_active_affiliations()[0]
    release = store.catalog_release()
    facts = ConfirmedFacts(skills=["Python"])
    draft = generate_grounded_draft(
        DraftRequest(
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            angle="builder_proof_of_work",
            candidateName="Aarav Mehta",
            confirmedFacts=facts,
        ),
        rec,
        catalog_release=release,
    )
    cited_ids = [eid for cl in draft.claimMap for eid in cl.evidenceIds]
    assert cited_ids

    # Simulate catalog curator marking cited evidence as revoked
    conn = sqlite3.connect(str(isolated_settings.catalog_db_path))
    try:
        with conn:
            conn.execute("UPDATE evidence SET review_status = 'revoked' WHERE id = ?", (cited_ids[0],))
    finally:
        conn.close()

    with pytest.raises(AppError) as exc_info:
        evaluate_draft_claims(
            DraftReviewRequest(
                draftId=draft.draftId,
                revision=1,
                affiliationId=rec.affiliation_id,
                profileVersion=1,
                catalogRelease=release,
                subject=draft.subject,
                body=draft.body,
                generatedClaimMap=draft.claimMap,
                confirmedUserClauses=[],
                confirmedFacts=facts,
            ),
            store,
            rec,
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "STALE_OR_REVOKED_EVIDENCE"


def test_all_affiliations_and_angles_stay_within_target_word_range(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    release = store.catalog_release()
    affs = store.list_active_affiliations()
    profiles = [
        ConfirmedFacts(),
        ConfirmedFacts(
            skills=["Python"],
            projects=[CandidateProject(id="p1", title="API", summary="Built REST API.")],
        ),
        ConfirmedFacts(
            skills=["Python", "FastAPI", "PostgreSQL"],
            projects=[
                CandidateProject(
                    id="p1",
                    title="Reconciliation Engine",
                    summary="Built a Python ledger streaming pipeline with sub-50ms validation latency.",
                )
            ],
            institutions=["IIT Bombay"],
            interests=["finops"],
        ),
    ]
    for facts in profiles:
        for rec in affs:
            for angle in ("builder_proof_of_work", "product_insight", "direct_role_ask"):
                draft = generate_grounded_draft(
                    DraftRequest(
                        affiliationId=rec.affiliation_id,
                        profileVersion=1,
                        catalogRelease=release,
                        angle=angle,  # type: ignore[arg-type]
                        candidateName="Aarav Mehta",
                        confirmedFacts=facts,
                    ),
                    rec,
                    catalog_release=release,
                )
                assert 70 <= draft.wordCount <= 130, (
                    rec.affiliation_id,
                    angle,
                    draft.wordCount,
                )
