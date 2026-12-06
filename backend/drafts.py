"""Grounded 3-angle outreach draft generator and conservative edit-diff validator."""

from __future__ import annotations

import hashlib
import re

from backend.catalog import AffiliationRecord, CatalogStore
from backend.errors import AppError
from backend.ranker import canonical_tag_set, canonicalize_tag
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
GREETING_RE = re.compile(
    r"^(hi|hello|hey|dear)\s+[^\s,.!?:;]+(\s+[^\s,.!?:;]+){0,2},$", re.IGNORECASE
)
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


TARGET_MIN_WORDS = 70
TARGET_MAX_WORDS = 130
SUBJECT_MAX_CHARS = 70
PROJECT_SENTENCE_MAX_WORDS = 40
CITATION_EXCLUDED_PREDICATES = frozenset({"contact_category", "discovery_listing"})
SIGNAL_KIND_PRIORITY = ("open_role", "hiring_signal", "product_launch", "funding_context")
LEADING_VERB_RE = re.compile(
    r"^(built|implemented|created|developed|designed|engineered|shipped|wrote|led|trained|"
    r"deployed|launched|automated|architected|optimi[sz]ed|migrated|scaled|prototyped)\b",
    re.IGNORECASE,
)
TITLE_NOISE_WORDS = frozenset(
    {"careers", "career", "jobs", "job", "openings", "opening", "roles", "role", "open", "join"}
)
TEAM_NOISE_WORDS = frozenset({"team", "teams", "growth"})
WORD_EXPANSIONS = {"eng": "engineering", "ops": "ops"}
PROPER_WORDS = frozenset(
    {
        "bengaluru",
        "chennai",
        "delhi",
        "gurugram",
        "hyderabad",
        "mumbai",
        "ncr",
        "noida",
        "pune",
        "india",
        "flo",
        "mcp",
        "gtm",
        "saas",
    }
)


def _fresh_evidence(rec: AffiliationRecord, predicate: str) -> str | None:
    for ev in rec.evidence:
        if ev.predicate == predicate and not ev.isStale:
            return ev.id
    return None


def _pick_company_evidence_id(rec: AffiliationRecord) -> str | None:
    """Evidence for company-level claims: the company profile, else the founder-role source.

    Contact observations and discovery listings never back message claims.
    """
    return (
        _fresh_evidence(rec, "company_profile")
        or _fresh_evidence(rec, "founder_role")
        or next(
            (
                ev.id
                for ev in rec.evidence
                if not ev.isStale and ev.predicate not in CITATION_EXCLUDED_PREDICATES
            ),
            None,
        )
    )


def _pick_fresh_signal(rec: AffiliationRecord):
    fresh = [s for s in rec.signals if not s.isStale]
    for kind in SIGNAL_KIND_PRIORITY:
        for sig in fresh:
            if sig.kind == kind:
                return sig
    return None


def _lower_first(text: str) -> str:
    """Lowercase a leading word unless it is an acronym or brand-style token (AI-native, B2B)."""
    if len(text) > 1 and (text[1].isupper() or text[1].isdigit()):
        return text
    return text[:1].lower() + text[1:]


def _natural_word(word: str) -> str:
    bare = word.strip(".,").lower()
    if bare in WORD_EXPANSIONS:
        return WORD_EXPANSIONS[bare]
    if (
        bare in PROPER_WORDS
        or any(ch.isupper() for ch in word[1:])
        or any(ch.isdigit() for ch in word)
    ):
        return word
    return word.lower()


def _join_list(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _signal_words(title: str, company_name: str, drop: frozenset[str]) -> list[str]:
    company_words = {w.lower() for w in company_name.split()}
    cleaned = re.sub(r"\([^)]*\)", " ", title)
    words = [
        w
        for w in cleaned.split()
        if w.lower() not in company_words and w.lower().strip(".,") not in drop
    ]
    while words and words[0] in {"&", "and", "-"}:
        words.pop(0)
    while words and words[-1] in {"&", "and", "-"}:
        words.pop()
    return [_natural_word(w) for w in words]


def _is_city_only(words: list[str], city: str) -> bool:
    return bool(words) and " ".join(words).lower() == city.lower()


def signal_sentence(sig, rec: AffiliationRecord) -> str:
    """Plain-language, evidence-bounded description of a dated signal (no internal jargon)."""
    company = rec.company_name
    if sig.kind == "open_role":
        words = _signal_words(sig.title, company, TITLE_NOISE_WORDS)
        if not words:
            return f"{company} has open roles listed"
        if _is_city_only(words, rec.city):
            return f"{company} is hiring in {rec.city}"
        return f"{company} is hiring for {' '.join(words)} roles"
    if sig.kind == "hiring_signal":
        words = _signal_words(sig.title, company, TEAM_NOISE_WORDS | TITLE_NOISE_WORDS)
        return (
            f"{company} is growing its {' '.join(words)} team"
            if words
            else f"{company} is growing its team"
        )
    if sig.kind == "product_launch":
        title = sig.title.strip()
        if title.lower().startswith(company.lower() + " "):
            title = "its " + title[len(company) + 1 :]
        return f"{company} recently launched {title}"
    return f"{company} recently shared {_lower_first(sig.title.strip())}"


def _company_phrase(rec: AffiliationRecord, *, name_company: bool = True) -> str:
    summary = _lower_first(rec.company_summary.strip().rstrip("."))
    builder = f"you're building at {rec.company_name}" if name_company else "your team is building"
    return f"the {summary} {builder}"


def _role_words(sig, rec: AffiliationRecord) -> list[str]:
    return _signal_words(sig.title, rec.company_name, TITLE_NOISE_WORDS)


def _pick_common_ground(facts: ConfirmedFacts, rec: AffiliationRecord) -> str | None:
    bg = rec.background
    cand_inst = {x.strip().lower(): x.strip() for x in facts.institutions if x.strip()}
    for item in bg.get("institutions") or []:
        key = str(item).strip().lower()
        if key in cand_inst:
            return f"I noticed we both studied at {cand_inst[key]}"
    cand_emp = {x.strip().lower(): x.strip() for x in facts.pastEmployers if x.strip()}
    for item in bg.get("pastEmployers") or []:
        key = str(item).strip().lower()
        if key in cand_emp:
            return f"I noticed we have both worked at {cand_emp[key]}"
    cand_int = {x.strip().lower(): x.strip() for x in facts.interests if x.strip()}
    for item in bg.get("interests") or []:
        key = str(item).strip().lower()
        if key in cand_int:
            return f"I noticed we share an interest in {cand_int[key]}"
    return None


def _smart_truncate(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[: limit + 1].rsplit(" ", 1)[0].rstrip(" ,;:&-—")
    return cut or text[:limit]


def _first_sentence(summary: str) -> tuple[str, bool]:
    """Return the first sentence of a project summary (capped), and whether it was shortened."""
    text = " ".join(summary.split())
    parts = SENTENCE_SPLIT_RE.split(text, maxsplit=1)
    first = parts[0].strip().rstrip(".")
    shortened = len(parts) > 1
    words = first.split()
    if len(words) > PROJECT_SENTENCE_MAX_WORDS:
        first = " ".join(words[:PROJECT_SENTENCE_MAX_WORDS]).rstrip(",;:") + "…"
        shortened = True
    return first, shortened


def _project_sentence(title: str, summary: str) -> str:
    label = title if title.lower().endswith("project") else f"{title} project"
    if LEADING_VERB_RE.match(summary):
        return f"For my {label}, I {_lower_first(summary)}"
    return f"In my {label}: {_lower_first(summary)}"


def _subject_for(req: DraftRequest, rec: AffiliationRecord, signal) -> str:
    company = rec.company_name
    facts = req.confirmedFacts
    if req.angle == "builder_proof_of_work":
        if facts.projects:
            room = SUBJECT_MAX_CHARS - len(f"{company}:  as a work sample")
            return f"{company}: {_smart_truncate(facts.projects[0].title, room)} as a work sample"
        return f"Early-career engineer interested in {company}"
    if req.angle == "product_insight":
        head = " ".join(_natural_word(w) for w in rec.sector.split("/")[0].split())
        return f"Question about {company}'s {head} work"
    if signal is not None and signal.kind == "open_role":
        words = _role_words(signal, rec)
        if words and not _is_city_only(words, rec.city):
            room = SUBJECT_MAX_CHARS - len(f"Interest in {company}'s  roles")
            return f"Interest in {company}'s {_smart_truncate(' '.join(words), room)} roles"
        return f"Interest in joining {company} in {rec.city}"
    return f"Early-career engineering interest at {company}"


def generate_grounded_draft(
    req: DraftRequest,
    rec: AffiliationRecord,
    catalog_release: str,
) -> DraftResponse:
    """Render a deterministic, citation-linked outreach draft strictly from approved facts.

    Citations: ``[1]`` marks claims backed by reviewed catalog evidence, ``[2]`` marks claims
    taken verbatim from the candidate's confirmed facts, and ``[1][2]`` marks sentences that join
    both (shared stack, common ground). Optional sentences (stack overlap,
    common ground, the dated signal) are dropped in that order if the body exceeds the
    70-130 word target; nothing is ever invented to pad a short draft.
    """
    if req.catalogRelease != catalog_release:
        raise AppError(
            status_code=409,
            code="STALE_CATALOG_RELEASE",
            message=f"Draft request targets release '{req.catalogRelease}', active is '{catalog_release}'.",
        )

    facts = req.confirmedFacts
    company = rec.company_name
    first_name = rec.display_name.split()[0]
    company_ev = _pick_company_evidence_id(rec)
    founder_ev = _fresh_evidence(rec, "founder_role") or company_ev
    signal = _pick_fresh_signal(rec)
    common_text = _pick_common_ground(facts, rec)
    warnings: list[str] = []
    if not common_text:
        warnings.append(
            "No verified shared school, employer or interest; the opening uses company context only."
        )
    if signal is None:
        warnings.append("No fresh dated signal for this company; the draft is an exploratory note.")

    # Keep the candidate's own spelling ("FastAPI", not the canonical "fastapi") in the copy.
    display_skill: dict[str, str] = {}
    for raw_skill in facts.skills:
        display_skill.setdefault(canonicalize_tag(raw_skill), raw_skill.strip())
    shared_canonical = sorted(set(display_skill) & canonical_tag_set(rec.skill_tags))
    shared_skills = [display_skill[c] for c in shared_canonical]
    top_project = facts.projects[0] if facts.projects else None

    def opening(include_signal: bool) -> tuple[str, list[str]]:
        ev_ids = [company_ev] if company_ev else []
        use_signal = include_signal and signal is not None
        if use_signal:
            ev_ids.append(signal.evidenceId)
        if req.angle == "direct_role_ask":
            if signal is not None and signal.kind == "open_role":
                # The role signal is the point of this angle, so it is never dropped.
                return (
                    f"I saw that {signal_sentence(signal, rec)} [1], and "
                    f"{_company_phrase(rec, name_company=False)} is exactly the kind of work I "
                    "want to contribute to.",
                    [*ev_ids, signal.evidenceId],
                )
            return (
                "I know there may not be a public opening that fits right now, but "
                f"{_company_phrase(rec)} [1] is exactly the kind of work I want to contribute to.",
                ev_ids,
            )
        lead = (
            "I've been following" if req.angle == "builder_proof_of_work" else "I've been studying"
        )
        text = f"{lead} {_company_phrase(rec)} [1]."
        if use_signal:
            if req.angle == "product_insight" and signal.kind == "product_launch":
                launch = signal_sentence(signal, rec).split(" recently launched ", 1)[1]
                text += f" The launch of {launch} especially caught my attention [1]."
            else:
                text += f" I also saw that {signal_sentence(signal, rec)} [1]."
        return text, ev_ids

    if top_project:
        sentence, shortened = _first_sentence(top_project.summary)
        if shortened:
            warnings.append(
                "Project summary shortened to its first sentence to keep the note concise."
            )
        proof_text = f"{_project_sentence(top_project.title, sentence)} [2]."
        proof_facts = [top_project.id]
    elif shared_skills:
        proof_text = (
            f"Most of my recent hands-on work has been in {_join_list(shared_skills[:3])} [2]."
        )
        proof_facts = [f"skill:{c}" for c in shared_canonical[:3]]
    elif facts.skills:
        proof_text = (
            f"I'm an early-career engineer working with {_join_list(facts.skills[:3])} [2]."
        )
        proof_facts = [f"skill:{s.strip().lower()}" for s in facts.skills[:3]]
        warnings.append(
            "No confirmed project or overlapping skill; the proof sentence stays general."
        )
    else:
        proof_text = (
            "I'm an early-career engineer looking for a team where I can learn quickly "
            "and ship real work."
        )
        proof_facts = []
        warnings.append(
            "No confirmed projects or skills; add facts to your profile for a stronger note."
        )

    stack_text = (
        f"I also work with {_join_list(shared_skills[:3])}, which overlaps with your team's stack [1][2]."
        if top_project and shared_skills
        else None
    )

    if req.angle == "builder_proof_of_work":
        cta_text = (
            f"If there's room on the {rec.city} team for an early-career engineer, I'd be glad to "
            "walk you through my work or take on a small, well-scoped task."
        )
    elif req.angle == "product_insight":
        cta_text = (
            "Would you be open to a 10-minute chat about where an early-career engineer could be "
            f"most useful at {company} right now?"
        )
    elif signal is not None and signal.kind == "open_role":
        cta_text = (
            "Could I share a short work sample and learn what you look for in early-career hires "
            "on this team?"
        )
    else:
        cta_text = "If you ever take on early-career engineers or interns, could I send you a short repo link?"

    signoff = f"Best,\n{req.candidateName.strip()}"

    # A statement of intent, not a factual claim: used only to lift very sparse notes to the
    # minimum length instead of inventing detail.
    intent_text = (
        "I'm looking for a small team where I can take ownership early, learn quickly and "
        "contribute to real work."
    )

    def assemble(
        include_stack: bool,
        include_common: bool,
        include_signal: bool,
        include_intent: bool = False,
    ):
        open_text, open_ev = opening(include_signal)
        clauses = [
            ClaimClause(
                clauseId="cl_1",
                citation="[1]",
                text=open_text,
                status="source_supported",
                evidenceIds=list(dict.fromkeys(open_ev)),
                candidateFactIds=[],
            )
        ]
        if include_common and common_text:
            clauses.append(
                ClaimClause(
                    clauseId="cl_common",
                    citation="[1][2]",
                    text=f"{common_text} [1][2].",
                    status="source_supported",
                    evidenceIds=[founder_ev] if founder_ev else [],
                    candidateFactIds=["profile:common_ground"],
                )
            )
        clauses.append(
            ClaimClause(
                clauseId="cl_2",
                citation="[2]" if proof_facts else "",
                text=proof_text,
                status="source_supported",
                evidenceIds=[],
                candidateFactIds=proof_facts,
            )
        )
        if include_stack and stack_text:
            clauses.append(
                ClaimClause(
                    clauseId="cl_stack",
                    citation="[1][2]",
                    text=stack_text,
                    status="source_supported",
                    evidenceIds=[company_ev] if company_ev else [],
                    candidateFactIds=[f"skill:{c}" for c in shared_canonical[:3]],
                )
            )
        if include_intent:
            clauses.append(
                ClaimClause(
                    clauseId="cl_intent",
                    citation="",
                    text=intent_text,
                    status="source_supported",
                    evidenceIds=[],
                    candidateFactIds=[],
                )
            )
        clauses.append(
            ClaimClause(
                clauseId="cl_3",
                citation="",
                text=cta_text,
                status="source_supported",
                evidenceIds=[company_ev] if company_ev else [],
                candidateFactIds=[],
            )
        )
        proof_block = " ".join(
            c.text for c in clauses if c.clauseId in {"cl_2", "cl_stack", "cl_intent"}
        )
        paragraphs = [f"Hi {first_name},", clauses[0].text]
        if include_common and common_text:
            paragraphs.append(clauses[1].text)
        paragraphs.extend([proof_block, cta_text, signoff])
        body = "\n\n".join(paragraphs)
        return clauses, body

    # Drop optional sentences in priority order until the body fits the word budget.
    variants = [
        (True, True, True),
        (False, True, True),
        (False, False, True),
        (False, False, False),
    ]
    clauses, body = assemble(*variants[0])
    for variant in variants[1:]:
        if len(body.split()) <= TARGET_MAX_WORDS:
            break
        clauses, body = assemble(*variant)
    if len(body.split()) < TARGET_MIN_WORDS:
        clauses, body = assemble(*variants[0], include_intent=True)
    word_count = len(body.split())
    if word_count < TARGET_MIN_WORDS:
        warnings.append(f"Draft is {word_count} words; add a project or skills for a fuller note.")

    subject = validate_safe_subject(
        _smart_truncate(_subject_for(req, rec, signal), SUBJECT_MAX_CHARS)
    )
    body_digest = hashlib.sha256(f"{subject}\n{body}".encode()).hexdigest()[:10]
    draft_seed = (
        f"{rec.affiliation_id}:{req.profileVersion}:{catalog_release}:{req.angle}:{body_digest}"
    )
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
