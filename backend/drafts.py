"""Grounded 3-angle outreach draft generator and conservative edit-diff validator."""

from __future__ import annotations

import hashlib
import re

from backend.catalog import AffiliationRecord, CatalogStore
from backend.errors import AppError
from backend.ranker import canonical_tag_set
from backend.schemas import (
    ClaimClause,
    ClaimSummaryCounts,
    ConfirmedFacts,
    DraftRequest,
    DraftResponse,
    DraftReviewRequest,
    OutreachAngle,
    validate_safe_subject,
)

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
CITATION_TAG_RE = re.compile(r"\[\d+\]")
GREETING_RE = re.compile(r"^(hi|hello|hey|dear)\s+[^\s,.!?:;]+(\s+[^\s,.!?:;]+){0,2},$", re.IGNORECASE)
SIGNOFF_LINES = frozenset(
    {
        "best,",
        "best regards,",
        "kind regards,",
        "warm regards,",
        "regards,",
        "thanks,",
        "thank you,",
        "many thanks,",
        "cheers,",
        "sincerely,",
    }
)
SIGNATURE_NAME_RE = re.compile(r"^[^\W\d_][\w'’.-]*(\s+[^\W\d_][\w'’.-]*){0,4}$")
ALL_ANGLES: tuple[OutreachAngle, ...] = (
    "builder_proof_of_work",
    "product_insight",
    "direct_role_ask",
)


def _normalize_clause(text: str) -> str:
    no_cit = CITATION_TAG_RE.sub("", text)
    return " ".join(no_cit.strip().lower().split())


def split_segments(body: str) -> list[str]:
    """Split a message body into sentence/line segments used by the claim diff."""
    return [seg.strip() for seg in SENTENCE_SPLIT_RE.split(body) if seg.strip()]


def segment_body(body: str) -> list[tuple[str, bool]]:
    """Split a body into (segment, is_structural) pairs for the claim diff.

    Greetings, recognised sign-offs and the signature-name line directly after a sign-off
    carry no factual claim. Everything else is a reviewable claim — including short free-form
    lines such as "Ex-Google SWE" — so the exemption is intentionally narrow.
    """
    pairs: list[tuple[str, bool]] = []
    after_signoff = False
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        norm = " ".join(line.lower().split())
        if GREETING_RE.match(norm) or norm in SIGNOFF_LINES:
            pairs.append((line, True))
            after_signoff = norm in SIGNOFF_LINES
            continue
        if after_signoff and SIGNATURE_NAME_RE.match(line):
            # Kept whole so initials ("Aarav R. Mehta") are not split into sentences.
            pairs.append((line, True))
            after_signoff = False
            continue
        after_signoff = False
        pairs.extend((seg, False) for seg in split_segments(line))
    return pairs


def build_supported_clause_bank(
    facts: ConfirmedFacts,
    rec: AffiliationRecord,
    catalog_release: str,
    profile_version: int,
) -> dict[str, ClaimClause]:
    """Regenerate every grounded clause the server would render for this profile and founder.

    Review never trusts a client-supplied claim map: a segment counts as source-supported only
    if it matches text the deterministic renderer produces from confirmed facts and live
    catalog evidence (across all angles, so switching angle never loses grounding).
    """
    bank: dict[str, ClaimClause] = {}
    for angle in ALL_ANGLES:
        draft = generate_grounded_draft(
            DraftRequest(
                affiliationId=rec.affiliation_id,
                profileVersion=profile_version,
                catalogRelease=catalog_release,
                angle=angle,
                confirmedFacts=facts,
            ),
            rec,
            catalog_release=catalog_release,
        )
        for clause in draft.claimMap:
            # A clause may span several sentences (e.g. a multi-sentence project summary),
            # so each sentence is registered individually against its parent clause.
            for seg in split_segments(clause.text):
                bank.setdefault(_normalize_clause(seg), clause)
    return bank


def _pick_company_evidence_id(rec: AffiliationRecord) -> str | None:
    for ev in rec.evidence:
        if ev.predicate in {"company_profile", "founder_role"} and not ev.isStale:
            return ev.id
    for ev in rec.evidence:
        if not ev.isStale:
            return ev.id
    return rec.evidence[0].id if rec.evidence else None


def _pick_fresh_signal(rec: AffiliationRecord):
    fresh = [s for s in rec.signals if not s.isStale]
    for kind in ("open_role", "hiring_signal", "product_launch", "funding_context"):
        for s in fresh:
            if s.kind == kind:
                return s
    return None


def _pick_common_ground(facts: ConfirmedFacts, rec: AffiliationRecord) -> str | None:
    bg = rec.background
    cand_inst = {x.strip().lower(): x.strip() for x in facts.institutions if x.strip()}
    for item in bg.get("institutions") or []:
        key = str(item).strip().lower()
        if key in cand_inst:
            return f"We share an academic background from {cand_inst[key]}"
    cand_emp = {x.strip().lower(): x.strip() for x in facts.pastEmployers if x.strip()}
    for item in bg.get("pastEmployers") or []:
        key = str(item).strip().lower()
        if key in cand_emp:
            return f"We both previously worked at {cand_emp[key]}"
    cand_int = {x.strip().lower(): x.strip() for x in facts.interests if x.strip()}
    for item in bg.get("interests") or []:
        key = str(item).strip().lower()
        if key in cand_int:
            return f"We share a strong focus on {cand_int[key]}"
    return None


def generate_grounded_draft(
    req: DraftRequest,
    rec: AffiliationRecord,
    catalog_release: str,
) -> DraftResponse:
    """Render a deterministic, citation-linked outreach draft strictly from approved facts."""
    if req.catalogRelease != catalog_release:
        raise AppError(
            status_code=409,
            code="STALE_CATALOG_RELEASE",
            message=f"Draft request targets release '{req.catalogRelease}', active is '{catalog_release}'.",
        )

    first_name = rec.display_name.split()[0]
    company_ev_id = _pick_company_evidence_id(rec)
    fresh_signal = _pick_fresh_signal(rec)
    common_sentence = _pick_common_ground(req.confirmedFacts, rec)
    warnings: list[str] = []

    if not common_sentence:
        warnings.append("No verified shared school/employer/interest; opening uses verified company context.")

    cand_skills = canonical_tag_set(req.confirmedFacts.skills)
    comp_skills = canonical_tag_set(rec.skill_tags)
    shared_skills = sorted(cand_skills & comp_skills)

    top_project = req.confirmedFacts.projects[0] if req.confirmedFacts.projects else None
    if top_project:
        summary_clean = top_project.summary.rstrip(".")
        bridge = (
            f", and I would value the chance to bring that execution to core engineering problems at {rec.company_name}"
            if len(summary_clean.split()) < 14
            else ""
        )
        proof_clause_text = (
            f"Recently I built {top_project.title}: {summary_clean}"
            + (f", working with {', '.join(shared_skills[:3])}" if shared_skills else "")
            + f"{bridge} [2]."
        )
        proof_fact_ids = [top_project.id]
    elif shared_skills:
        proof_clause_text = (
            f"My recent hands-on engineering work centers on {', '.join(shared_skills[:4])} [2], "
            f"and I would love to apply those skills to the technical problems {rec.company_name} is solving in {rec.sector.lower()}."
        )
        proof_fact_ids = [f"skill:{s}" for s in shared_skills[:4]]
    else:
        skill_hint = (
            f"across {', '.join(req.confirmedFacts.skills[:3])}"
            if req.confirmedFacts.skills
            else "on practical engineering systems"
        )
        proof_clause_text = (
            f"I am an early-career builder working {skill_hint} [2] "
            f"and want to learn how {rec.company_name} approaches core technical challenges in {rec.sector.lower()}."
        )
        proof_fact_ids = ["profile:general"]
        warnings.append("Candidate provided limited project/skill facts; proof clause kept minimal.")

    # Build signal / company opening clause
    opening_ev_ids: list[str] = []
    if company_ev_id:
        opening_ev_ids.append(company_ev_id)

    if req.angle == "builder_proof_of_work":
        subject = f"{(top_project.title if top_project else rec.sector)[:38]} note for {rec.company_name}"
        if fresh_signal:
            opening_ev_ids.append(fresh_signal.evidenceId)
            opening_text = (
                f"I saw {rec.company_name}'s recent {fresh_signal.title} signal and have been following "
                f"your work on {rec.company_summary.rstrip('.')} [1]."
            )
        else:
            opening_text = (
                f"I have been closely studying {rec.company_name}'s focus on "
                f"{rec.company_summary.rstrip('.')} [1]."
            )
        cta_text = (
            f"If your {rec.city} team has room for an early-career builder, I would be glad to share "
            "a short technical walkthrough or contribute to a focused engineering task."
        )
    elif req.angle == "product_insight":
        subject = f"Question on {rec.company_name}'s {rec.sector.split('/')[0].strip()} workflow"
        opening_text = (
            f"Studying {rec.company_name}'s approach to {rec.company_summary.rstrip('.')} "
            f"stood out because {rec.selection_reason.rstrip('.')} [1]."
        )
        if fresh_signal:
            opening_ev_ids.append(fresh_signal.evidenceId)
            cta_text = (
                f"Given your {fresh_signal.title} signal, would you be open to a brief 10-minute chat "
                "on where an early-career engineer could help?"
            )
        else:
            cta_text = (
                "Would you be open to a short note exchange on the toughest engineering bottleneck "
                f"on {rec.company_name}'s roadmap right now?"
            )
    else:  # direct_role_ask
        if fresh_signal and fresh_signal.kind == "open_role":
            subject = f"Early-career interest: {fresh_signal.title[:35]} at {rec.company_name}"
            opening_ev_ids.append(fresh_signal.evidenceId)
            opening_text = (
                f"I noticed {rec.company_name}'s {fresh_signal.title} opening in {rec.city} [1] "
                f"while researching teams solving {rec.company_summary.rstrip('.')}."
            )
            cta_text = (
                "Could I share my work sample and learn what you value most in an early-career hire for this team?"
            )
        else:
            subject = f"Exploring early-career engineering at {rec.company_name}"
            if fresh_signal:
                opening_ev_ids.append(fresh_signal.evidenceId)
            opening_text = (
                f"I know {rec.company_name} may not have a junior listing posted publicly right now, "
                f"but your work on {rec.company_summary.rstrip('.')} [1] matches what I want to build."
            )
            cta_text = (
                "If you occasionally take on early-career engineers or interns, may I send a brief repo link?"
            )

    subject = validate_safe_subject(subject[:70])

    clauses: list[ClaimClause] = [
        ClaimClause(
            clauseId="cl_1",
            citation="[1]",
            text=opening_text,
            status="source_supported",
            evidenceIds=list(dict.fromkeys(opening_ev_ids)),
            candidateFactIds=[],
        )
    ]

    paragraphs = [f"Hi {first_name},", opening_text]
    if common_sentence:
        cl_cg = ClaimClause(
            clauseId="cl_common",
            citation="[1]",
            text=f"{common_sentence}.",
            status="source_supported",
            evidenceIds=list(dict.fromkeys(opening_ev_ids)),
            candidateFactIds=["profile:common_ground"],
        )
        clauses.append(cl_cg)
        paragraphs.append(cl_cg.text)

    cl_proof = ClaimClause(
        clauseId="cl_2",
        citation="[2]",
        text=proof_clause_text,
        status="source_supported",
        evidenceIds=[],
        candidateFactIds=proof_fact_ids,
    )
    clauses.append(cl_proof)
    paragraphs.append(proof_clause_text)

    cl_cta = ClaimClause(
        clauseId="cl_3",
        citation="",
        text=cta_text,
        status="source_supported",
        evidenceIds=list(dict.fromkeys(opening_ev_ids)),
        candidateFactIds=[],
    )
    clauses.append(cl_cta)
    paragraphs.append(cta_text)

    paragraphs.append(f"Best,\n{req.candidateName.strip()}")
    body = "\n\n".join(paragraphs)
    word_count = len(body.split())

    draft_seed = f"{rec.affiliation_id}:{req.profileVersion}:{catalog_release}:{req.angle}:{word_count}"
    draft_id = "drf_" + hashlib.sha256(draft_seed.encode("utf-8")).hexdigest()[:12]

    return DraftResponse(
        draftId=draft_id,
        revision=1,
        affiliationId=rec.affiliation_id,
        profileVersion=req.profileVersion,
        catalogRelease=catalog_release,
        angle=req.angle,
        mode="grounded_template",
        subject=subject,
        body=body,
        wordCount=word_count,
        claimMap=clauses,
        warnings=warnings,
    )


def evaluate_draft_claims(
    req: DraftReviewRequest,
    catalog: CatalogStore,
    rec: AffiliationRecord,
) -> tuple[list[ClaimClause], ClaimSummaryCounts]:
    """Perform conservative clause diffing and verify cited catalog evidence freshness.

    ``req.generatedClaimMap`` is advisory only: its evidence IDs are re-checked so a draft
    citing since-revoked evidence is sent back for regeneration, but source support is
    decided exclusively against the server-regenerated clause bank.
    """
    if rec.active_status != "active" or rec.status != "current":
        raise AppError(
            status_code=409,
            code="STALE_AFFILIATION",
            message="Target founder affiliation is no longer active.",
        )

    client_cited = [eid for cl in req.generatedClaimMap for eid in cl.evidenceIds]
    _raise_if_stale(catalog, client_cited)

    supported_bank = build_supported_clause_bank(
        req.confirmedFacts, rec, req.catalogRelease, req.profileVersion
    )
    confirmed_user_set = {_normalize_clause(c) for c in req.confirmedUserClauses if c.strip()}

    evaluated: list[ClaimClause] = []
    supported_cnt = 0
    user_confirmed_cnt = 0
    unresolved_cnt = 0

    for idx, (seg, is_structural) in enumerate(segment_body(req.body), start=1):
        if is_structural:
            continue
        norm = _normalize_clause(seg)
        if not norm:
            continue

        matched_gen = supported_bank.get(norm)
        if matched_gen is not None:
            evaluated.append(
                ClaimClause(
                    clauseId=matched_gen.clauseId,
                    citation=matched_gen.citation,
                    text=seg,
                    status="source_supported",
                    evidenceIds=matched_gen.evidenceIds,
                    candidateFactIds=matched_gen.candidateFactIds,
                )
            )
            supported_cnt += 1
        elif norm in confirmed_user_set:
            evaluated.append(
                ClaimClause(
                    clauseId=f"cl_user_{idx}",
                    citation="",
                    text=seg,
                    status="user_confirmed",
                    evidenceIds=[],
                    candidateFactIds=[],
                )
            )
            user_confirmed_cnt += 1
        else:
            evaluated.append(
                ClaimClause(
                    clauseId=f"cl_edit_{idx}",
                    citation="",
                    text=seg,
                    status="unresolved",
                    evidenceIds=[],
                    candidateFactIds=[],
                )
            )
            unresolved_cnt += 1

    _raise_if_stale(catalog, [eid for cl in evaluated for eid in cl.evidenceIds])

    summary = ClaimSummaryCounts(
        sourceSupported=supported_cnt,
        userConfirmed=user_confirmed_cnt,
        unresolved=unresolved_cnt,
    )
    return evaluated, summary


def _raise_if_stale(catalog: CatalogStore, evidence_ids: list[str]) -> None:
    stale_ev = catalog.find_stale_or_revoked_evidence(list(dict.fromkeys(evidence_ids)))
    if stale_ev:
        raise AppError(
            status_code=409,
            code="STALE_OR_REVOKED_EVIDENCE",
            message=(
                f"Cited catalog evidence is stale or revoked: {', '.join(stale_ev)}. "
                "Regenerate the draft."
            ),
        )
