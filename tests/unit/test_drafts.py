"""Grounded 3-angle draft planner, edit-diff claim meter, and stale evidence checks."""

from __future__ import annotations

import sqlite3

import pytest
from backend.catalog import CatalogStore
from backend.config import Settings
from backend.drafts import evaluate_draft_claims, generate_grounded_draft
from backend.errors import AppError
from backend.schemas import (
    CandidateProject,
    ClaimClause,
    ConfirmedFacts,
    DraftRequest,
    DraftReviewRequest,
)


@pytest.mark.parametrize("angle", ["builder_proof_of_work", "product_insight", "direct_role_ask"])
def test_all_three_angles_render_grounded_clauses(isolated_settings: Settings, angle: str) -> None:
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
            conn.execute(
                "UPDATE evidence SET review_status = 'revoked' WHERE id = ?", (cited_ids[0],)
            )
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


def _first_draft(store: CatalogStore, facts: ConfirmedFacts, angle: str = "builder_proof_of_work"):
    rec = store.list_active_affiliations()[0]
    release = store.catalog_release()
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
    return rec, release, draft


def _review(store, rec, release, draft, facts, body, claim_map=None, confirmed=None):
    return evaluate_draft_claims(
        DraftReviewRequest(
            draftId=draft.draftId,
            revision=2,
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            subject=draft.subject,
            body=body,
            generatedClaimMap=draft.claimMap if claim_map is None else claim_map,
            confirmedUserClauses=confirmed or [],
            confirmedFacts=facts,
        ),
        store,
        rec,
    )


def test_forged_client_claim_map_cannot_mark_fabrications_supported(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    facts = ConfirmedFacts(skills=["Python"])
    rec, release, draft = _first_draft(store, facts)
    fabricated = "I led the payments team at Google for five years and grew revenue tenfold."
    forged_map = [
        *draft.claimMap,
        ClaimClause(
            clauseId="cl_forged",
            citation="[9]",
            text=fabricated,
            status="source_supported",
            evidenceIds=[],
            candidateFactIds=[],
        ),
    ]
    evaluated, summary = _review(
        store, rec, release, draft, facts, draft.body + "\n\n" + fabricated, claim_map=forged_map
    )
    assert summary.unresolved == 1
    assert [c.text for c in evaluated if c.status == "unresolved"] == [fabricated]


def test_review_ignores_empty_client_claim_map_for_untouched_draft(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    facts = ConfirmedFacts(skills=["Python", "FastAPI"])
    rec, release, draft = _first_draft(store, facts, angle="direct_role_ask")
    _, summary = _review(store, rec, release, draft, facts, draft.body, claim_map=[])
    assert summary.unresolved == 0
    assert summary.sourceSupported >= 3


def test_short_free_form_lines_are_reviewed_as_claims(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    facts = ConfirmedFacts(skills=["Python"])
    rec, release, draft = _first_draft(store, facts)
    for injected in ("Ex-Google SWE", "IIT topper", "Hi Satya, ex-Googler here,"):
        body = draft.body.replace("\n\nBest,", f"\n\n{injected}\n\nBest,")
        evaluated, summary = _review(store, rec, release, draft, facts, body)
        assert summary.unresolved == 1, injected
        assert any(c.status == "unresolved" and c.text == injected for c in evaluated)


def test_signature_after_signoff_is_structural(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    facts = ConfirmedFacts(skills=["Python"])
    rec, release, draft = _first_draft(store, facts)
    body = draft.body.replace("Best,\nAarav Mehta", "Thanks,\nAarav R. Mehta")
    _, summary = _review(store, rec, release, draft, facts, body)
    assert summary.unresolved == 0


def test_multi_sentence_project_summary_stays_supported(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    facts = ConfirmedFacts(
        skills=["Python"],
        projects=[
            CandidateProject(
                id="p1",
                title="Ledger Service",
                summary="Built a reconciliation API in FastAPI. It validates bank settlement files.",
            )
        ],
    )
    rec, release, draft = _first_draft(store, facts)
    _, summary = _review(store, rec, release, draft, facts, draft.body)
    assert summary.unresolved == 0


def test_changed_profile_facts_unground_previous_project_claims(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    facts = ConfirmedFacts(
        skills=["Python"],
        projects=[CandidateProject(id="p1", title="Ledger Service", summary="Built a ledger API.")],
    )
    rec, release, draft = _first_draft(store, facts)
    _, summary = _review(store, rec, release, draft, ConfirmedFacts(skills=["Python"]), draft.body)
    assert summary.unresolved >= 1


_COPY_PROFILES = {
    "empty": ConfirmedFacts(),
    "skills_only": ConfirmedFacts(skills=["Python", "Go"]),
    "no_overlap": ConfirmedFacts(skills=["Haskell"]),
    "rich": ConfirmedFacts(
        skills=["Python", "FastAPI", "PostgreSQL", "React"],
        projects=[
            CandidateProject(
                id="p1",
                title="Ledger Pipeline",
                summary="Built a Python service validating bank settlement files.",
            )
        ],
        institutions=["IIT Bombay"],
        interests=["finops"],
    ),
    "long_summary": ConfirmedFacts(
        skills=["Python"],
        projects=[
            CandidateProject(
                id="p1",
                title="A Very Long Project Title For A Settlement Reconciliation Platform",
                summary=" ".join(["Built a reconciliation engine"] + ["with careful checks"] * 20)
                + ". Then more detail.",
            )
        ],
    ),
}


def _all_drafts(store: CatalogStore):
    release = store.catalog_release()
    for name, facts in _COPY_PROFILES.items():
        for rec in store.list_active_affiliations():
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
                yield name, facts, rec, draft


def test_draft_copy_reads_naturally_and_never_leaks_internal_text(
    isolated_settings: Settings,
) -> None:
    store = CatalogStore(isolated_settings)
    for name, _facts, rec, draft in _all_drafts(store):
        context = (name, rec.affiliation_id, draft.angle)
        lowered = draft.body.lower()
        assert " signal" not in lowered, context
        assert rec.selection_reason.rstrip(".") not in draft.body, context
        assert ": built " not in lowered, context
        assert 70 <= draft.wordCount <= 130, (*context, draft.wordCount)
        assert len(draft.subject) <= 70, context
        assert not draft.subject.endswith(("&", "-", ",", ":")), context


def test_citations_map_to_the_right_kind_of_source(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    for name, facts, rec, draft in _all_drafts(store):
        excluded = {
            ev.id
            for ev in rec.evidence
            if ev.predicate in {"contact_category", "discovery_listing"}
        }
        skills = {s.lower() for s in facts.skills}
        for clause in draft.claimMap:
            context = (name, rec.affiliation_id, draft.angle, clause.clauseId)
            assert not excluded & set(clause.evidenceIds), context
            if "[1]" in clause.text:
                assert clause.evidenceIds, context
            if "[2]" in clause.text:
                assert clause.candidateFactIds, context
            if clause.clauseId in {"cl_stack", "cl_common"}:
                # Both sentences mix the founder's evidence with the candidate's own facts.
                assert clause.citation == "[1][2]", context
                assert clause.text.endswith("[1][2]."), context
            if clause.clauseId == "cl_stack":
                listed = clause.text.split("I also work with ", 1)[1].split(", which")[0]
                named = {part.strip().lower() for part in listed.replace(" and ", ", ").split(",")}
                assert named <= skills, context


def test_signal_sentences_are_plain_language(isolated_settings: Settings) -> None:
    from backend.drafts import signal_sentence

    store = CatalogStore(isolated_settings)
    for rec in store.list_active_affiliations():
        for sig in rec.signals:
            sentence = signal_sentence(sig, rec)
            assert sentence.startswith(rec.company_name), sentence
            assert "careers" not in sentence.lower() and "join " not in sentence.lower(), sentence
            assert "  " not in sentence, sentence
