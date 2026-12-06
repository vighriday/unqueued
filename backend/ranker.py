"""Keyless hybrid semantic + structured ranking engine with unknown-aware bounds."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np

from backend.catalog import AffiliationRecord, hub_for_city
from backend.config import RANK_VERSION
from backend.embeddings import FastEmbedRuntime, lexical_overlap_score, tokenize_lexical
from backend.errors import AppError
from backend.schemas import (
    ConfirmedFacts,
    FeatureScoreDetail,
    MatchesRequest,
    MatchesResponse,
    MatchFeatures,
    MatchResultItem,
)

SKILL_ALIASES: dict[str, str] = {
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "python3": "python",
    "postgres": "postgresql",
    "pg": "postgresql",
    "k8s": "kubernetes",
    "reactjs": "react",
    "react.js": "react",
    "nextjs": "next.js",
    "nodejs": "node.js",
    "node": "node.js",
    "golang": "go",
    "ml": "machine-learning",
    "machine learning": "machine-learning",
    "ai": "artificial-intelligence",
    "artificial intelligence": "artificial-intelligence",
    "llm": "llms",
    "llmops": "llmops",
    "rag": "retrieval",
    "distributed systems": "distributed-systems",
    "voice ai": "voice-ai",
    "speech ai": "voice-ai",
    "computer vision": "computer-vision",
    "cv": "computer-vision",
    "data engineering": "data-engineering",
    "cloud infra": "cloud-infrastructure",
    "cloud infrastructure": "cloud-infrastructure",
    "devops": "devops",
    "finops": "finops",
    "api": "apis",
    "rest": "apis",
}

W_SKILLS = 35.0
W_PROJECT = 30.0
W_TIMING = 15.0
W_PREFS = 15.0
W_PREF_SUB = 3.75
W_COMMON = 5.0


WORD_RE = re.compile(r"[a-z0-9][a-z0-9.+#-]*")


def word_tokens(text: str) -> list[str]:
    """Lowercase word tokens without stopword filtering (used for label matching)."""
    return WORD_RE.findall(text.lower())


def phrase_matches(wanted: str, label: str) -> bool:
    """True when every word of ``wanted`` appears as a whole word in ``label``.

    Replaces raw substring checks, which let "ai" match "supply chain" or "saas".
    """
    want = word_tokens(wanted)
    if not want:
        return False
    have = set(word_tokens(label))
    return all(tok in have for tok in want)


def canonicalize_tag(raw: str) -> str:
    cleaned = " ".join(raw.strip().lower().split())
    if cleaned in SKILL_ALIASES:
        return SKILL_ALIASES[cleaned]
    hyphenated = cleaned.replace("_", "-").replace(" ", "-")
    return SKILL_ALIASES.get(hyphenated, hyphenated)


def canonical_tag_set(tags: list[str]) -> set[str]:
    return {canonicalize_tag(t) for t in tags if t and t.strip()}


def compute_interval_bounds(
    components: list[tuple[float, float | None]],
) -> tuple[float, float, float]:
    """Compute exact (floor L, upper U, coverage C) from (weight, score_or_none) pairs.

    Unknown (None) stays outside coverage C and expands [L, U] without renormalization.
    Raises ValueError on any non-finite or out-of-range input.
    """
    floor = 0.0
    coverage = 0.0
    total_weight = 0.0
    for weight, score in components:
        if not math.isfinite(weight) or weight < 0.0:
            raise ValueError(f"Invalid non-finite or negative feature weight: {weight}")
        total_weight += weight
        if score is not None:
            if not math.isfinite(score) or score < 0.0 or score > 1.0:
                raise ValueError(f"Invalid feature score outside [0, 1]: {score}")
            floor += weight * score
            coverage += weight

    if total_weight > 100.0 + 1e-6 or coverage > 100.0 + 1e-6:
        raise ValueError(f"Weight sum exceeded 100: coverage={coverage}, total={total_weight}")

    floor = min(100.0, max(0.0, round(floor, 6)))
    coverage = min(100.0, max(0.0, round(coverage, 6)))
    upper = min(100.0, max(floor, round(floor + (100.0 - coverage), 6)))
    if not (math.isfinite(floor) and math.isfinite(upper) and math.isfinite(coverage)):
        raise ValueError("Computed non-finite score bounds.")
    return floor, upper, coverage


def _score_skills(facts: ConfirmedFacts, rec: AffiliationRecord) -> tuple[float | None, list[str]]:
    cand_tags = canonical_tag_set(facts.skills)
    company_tags = canonical_tag_set(rec.skill_tags)
    for sig in rec.signals:
        if not sig.isStale:
            company_tags.update(canonical_tag_set(sig.roleTags))
    if not cand_tags or not company_tags:
        return None, []
    matched = sorted(cand_tags & company_tags)
    score = min(1.0, max(0.0, len(matched) / len(company_tags)))
    return round(score, 6), matched


def _score_timing(facts: ConfirmedFacts, rec: AffiliationRecord) -> tuple[float | None, str | None]:
    fresh_signals = [s for s in rec.signals if not s.isStale]
    if not fresh_signals:
        return None, None

    cand_role_tokens = tokenize_lexical(" ".join(facts.targetRoles + facts.skills))
    best_score = 0.0
    best_why_now: str | None = None

    for sig in fresh_signals:
        observed = f" · observed {sig.observedAt[:10]}" if sig.observedAt else ""
        if sig.kind == "open_role":
            sig_tokens = tokenize_lexical(sig.title + " " + " ".join(sig.roleTags))
            # Without stated roles or skills, relevance of the opening cannot be shown.
            relevant = bool(cand_role_tokens & sig_tokens)
            val = 1.0 if relevant else 0.5
            label = "Relevant open roles" if relevant else "Open roles (outside stated focus)"
            why = f"{label}: {sig.title}{observed}."
        elif sig.kind in {"hiring_signal", "product_launch", "funding_context"}:
            val = 0.5
            label = {
                "hiring_signal": "Team growth signal",
                "product_launch": "Recent product launch",
                "funding_context": "Funding context (not a job opening)",
            }[sig.kind]
            why = f"{label}: {sig.title}{observed}."
        else:  # no_open_roles
            val = 0.0
            why = f"No open roles published: {sig.title}{observed}."

        if val >= best_score:
            best_score = val
            best_why_now = why

    return best_score, best_why_now


def _score_preferences(
    req: MatchesRequest, rec: AffiliationRecord
) -> tuple[float | None, float, bool, list[str]]:
    """Evaluate 4 equal 3.75-weight preference subfeatures; return (avg_score, known_weight, excluded, hard_unknowns)."""
    prefs = req.preferences
    subscores: list[float] = []
    hard_unknowns: list[str] = []

    # 1. Sector
    if prefs.sector is not None:
        want = prefs.sector.value.strip()
        matched = (
            phrase_matches(want, rec.sector)
            or phrase_matches(rec.sector, want)
            or bool(
                tokenize_lexical(want) & tokenize_lexical(rec.sector + " " + rec.company_summary)
            )
        )
        if prefs.sector.hard and not matched:
            return None, 0.0, True, hard_unknowns
        subscores.append(1.0 if matched else 0.0)

    # 2. Role
    if prefs.role is not None:
        want_role = prefs.role.value.strip().lower()
        want_tokens = tokenize_lexical(want_role)
        fresh_signals = [s for s in rec.signals if not s.isStale]
        if not fresh_signals and not rec.skill_tags:
            if prefs.role.hard:
                hard_unknowns.append("role: no reviewed hiring or stack tags available")
        else:
            sig_text = " ".join(s.title + " " + " ".join(s.roleTags) for s in fresh_signals)
            stack_text = " ".join(rec.skill_tags)
            if want_tokens & tokenize_lexical(sig_text):
                subscores.append(1.0)
            elif want_tokens & tokenize_lexical(stack_text):
                subscores.append(0.5)
            else:
                if prefs.role.hard:
                    return None, 0.0, True, hard_unknowns
                subscores.append(0.0)

    # 3. Location / Remote
    if prefs.locationOrRemote is not None:
        want_loc = prefs.locationOrRemote.value.strip().lower()
        city_lower = rec.city.strip().lower()
        if want_loc in {"india", "any"}:
            subscores.append(1.0)
        elif want_loc == "non-bengaluru":
            ok = city_lower != "bengaluru"
            if prefs.locationOrRemote.hard and not ok:
                return None, 0.0, True, hard_unknowns
            subscores.append(1.0 if ok else 0.0)
        elif "remote" in want_loc:
            # Hybrid / remote nuance from company summary or signal text
            combined = (
                rec.company_summary + " " + " ".join(s.summary for s in rec.signals)
            ).lower()
            if "remote" in combined or city_lower in want_loc:
                subscores.append(1.0)
            else:
                if prefs.locationOrRemote.hard:
                    return None, 0.0, True, hard_unknowns
                subscores.append(0.5)
        else:
            city_match = (
                city_lower in want_loc
                or want_loc in city_lower
                or (
                    want_loc in {"ncr", "delhi", "delhi ncr", "gurugram", "noida"}
                    and city_lower in {"new delhi", "delhi ncr", "gurugram", "noida"}
                )
            )
            if prefs.locationOrRemote.hard and not city_match:
                return None, 0.0, True, hard_unknowns
            subscores.append(1.0 if city_match else 0.0)

    # 4. Stage (nullable on company)
    if prefs.stage is not None:
        if rec.stage is None or not rec.stage.strip():
            if prefs.stage.hard:
                hard_unknowns.append("stage: company funding stage is not documented")
        else:
            stage_match = phrase_matches(prefs.stage.value, rec.stage) or phrase_matches(
                rec.stage, prefs.stage.value
            )
            if prefs.stage.hard and not stage_match:
                return None, 0.0, True, hard_unknowns
            subscores.append(1.0 if stage_match else 0.0)

    if not subscores:
        return None, 0.0, False, hard_unknowns

    known_weight = round(W_PREF_SUB * len(subscores), 6)
    avg_score = round(sum(subscores) / len(subscores), 6)
    return avg_score, known_weight, False, hard_unknowns


def _score_common_ground(
    facts: ConfirmedFacts, rec: AffiliationRecord
) -> tuple[float | None, list[str]]:
    bg = rec.background
    cand_inst = {x.strip().lower() for x in facts.institutions if x.strip()}
    cand_emp = {x.strip().lower() for x in facts.pastEmployers if x.strip()}
    cand_int = {x.strip().lower() for x in facts.interests if x.strip()}

    f_inst = {str(x).strip().lower() for x in bg.get("institutions") or [] if str(x).strip()}
    f_emp = {str(x).strip().lower() for x in bg.get("pastEmployers") or [] if str(x).strip()}
    f_int = {str(x).strip().lower() for x in bg.get("interests") or [] if str(x).strip()}

    overlaps: list[str] = []
    for item in sorted(cand_inst & f_inst):
        overlaps.append(f"Shared institution background: {item}")
    for item in sorted(cand_emp & f_emp):
        overlaps.append(f"Shared prior company background: {item}")
    for item in sorted(cand_int & f_int):
        overlaps.append(f"Shared technical/domain interest: {item}")

    # Also match explicit candidate interests directly against company sector tokens if founder listed interests.
    sector_tokens = tokenize_lexical(rec.sector)
    for intr in sorted(cand_int):
        if intr in sector_tokens or tokenize_lexical(intr) & sector_tokens:
            label = f"Aligned sector focus: {intr}"
            if label not in overlaps and f_int:
                overlaps.append(label)

    if overlaps:
        return 1.0, overlaps

    cand_has_any = bool(cand_inst or cand_emp or cand_int)
    founder_has_any = bool(f_inst or f_emp or f_int)
    if cand_has_any and founder_has_any:
        return 0.0, []
    return None, []


@dataclass
class RankerService:
    """Stateless ranking coordinator combining FastEmbed cosine and structured rules."""

    embeddings: FastEmbedRuntime

    def _resolve_mode(
        self,
        affiliations: list[AffiliationRecord],
        catalog_release: str,
        project_texts: list[str],
        force_lexical: bool,
    ) -> tuple[str, str | None, np.ndarray | None]:
        """Pick one ranking mode for the whole request so raw scores stay comparable.

        Capacity saturation (429) is surfaced to the caller; any other model or vector
        failure degrades the request to the labeled lexical mode with a reason.
        """
        if force_lexical:
            return "lexical", "Lexical mode requested.", None
        if self.embeddings.mode == "lexical":
            return "lexical", "Lexical mode configured by the operator.", None
        if not self.embeddings.is_semantic_ready(catalog_release):
            return (
                "lexical",
                "Semantic model or catalog vectors unavailable; lexical fallback.",
                None,
            )
        missing = sorted(
            {
                r.company_id
                for r in affiliations
                if self.embeddings.get_company_vector(r.company_id) is None
            }
        )
        if missing:
            noun = "company" if len(missing) == 1 else "companies"
            return (
                "lexical",
                f"Catalog vectors missing for {len(missing)} {noun}; lexical fallback.",
                None,
            )
        if not project_texts:
            return "hybrid_semantic", None, None
        try:
            return "hybrid_semantic", None, self.embeddings.embed_texts(project_texts)
        except AppError as exc:
            if exc.status_code == 429:
                raise
            return (
                "lexical",
                f"Semantic inference unavailable ({exc.code}); lexical fallback.",
                None,
            )
        except Exception as exc:  # noqa: BLE001 - any model failure must degrade, not 500
            return (
                "lexical",
                f"Semantic inference failed ({type(exc).__name__}); lexical fallback.",
                None,
            )

    def rank(
        self,
        req: MatchesRequest,
        affiliations: list[AffiliationRecord],
        catalog_release: str,
        force_lexical: bool = False,
    ) -> MatchesResponse:
        project_texts = [f"{p.title}. {p.summary}" for p in req.confirmedFacts.projects]
        active_mode, mode_reason, project_vecs = self._resolve_mode(
            affiliations, catalog_release, project_texts, force_lexical
        )

        eligible_results: list[MatchResultItem] = []

        for rec in affiliations:
            if rec.active_status != "active" or rec.status != "current":
                continue

            # Explicit discovery filters
            if req.filters.city and rec.city.lower() != req.filters.city.strip().lower():
                continue
            if (
                req.filters.hub
                and hub_for_city(rec.city).lower() != req.filters.hub.strip().lower()
            ):
                continue
            if req.filters.sector and not phrase_matches(req.filters.sector, rec.sector):
                continue
            if req.filters.nonBengaluruOnly and rec.city.lower() == "bengaluru":
                continue
            if req.filters.nonYcOnly and "yc_directory" in rec.source_families:
                continue

            pref_score, pref_known_w, excluded, hard_unknowns = _score_preferences(req, rec)
            if excluded:
                continue

            skill_score, matched_skills = _score_skills(req.confirmedFacts, rec)

            project_score: float | None = None
            if project_texts:
                if active_mode == "hybrid_semantic" and project_vecs is not None:
                    comp_vec = self.embeddings.get_company_vector(rec.company_id)
                    if comp_vec is not None:
                        sims = project_vecs @ comp_vec
                        if not np.all(np.isfinite(sims)):
                            raise ValueError("Non-finite cosine similarity computed.")
                        raw_max = float(np.max(sims))
                        project_score = round(min(1.0, max(0.0, raw_max)), 6)
                if project_score is None:
                    project_score = lexical_overlap_score(
                        project_texts, rec.company_embedding_text()
                    )

            timing_score, why_now = _score_timing(req.confirmedFacts, rec)
            common_score, common_items = _score_common_ground(req.confirmedFacts, rec)

            components: list[tuple[float, float | None]] = [
                (W_SKILLS, skill_score),
                (W_PROJECT, project_score),
                (W_TIMING, timing_score),
                (pref_known_w, pref_score),
                (W_COMMON, common_score),
            ]
            floor, upper, coverage = compute_interval_bounds(components)

            reasons: list[str] = []
            if matched_skills:
                reasons.append(
                    f"Matched {len(matched_skills)} confirmed tag(s): {', '.join(matched_skills[:5])}."
                )
            elif skill_score is not None:
                reasons.append("Candidate skills evaluated against reviewed company tags.")
            if project_score is not None:
                mode_label = (
                    "Semantic project similarity"
                    if active_mode == "hybrid_semantic"
                    else "Lexical project overlap"
                )
                reasons.append(
                    f"{mode_label} score {project_score:.2f} with {rec.company_name}'s focus."
                )
            if why_now:
                reasons.append(why_now)
            if not reasons:
                reasons.append(
                    "Eligible active startup in India; add skills or projects for sharper evidence coverage."
                )

            ev_ids = [ev.id for ev in rec.evidence if not ev.isStale]
            if not ev_ids:
                ev_ids = [ev.id for ev in rec.evidence]

            eligible_results.append(
                MatchResultItem(
                    affiliationId=rec.affiliation_id,
                    founderName=rec.display_name,
                    founderRole=rec.role,
                    companyId=rec.company_id,
                    companyName=rec.company_name,
                    city=rec.city,
                    sector=rec.sector,
                    stage=rec.stage,
                    indiaPresenceType=rec.india_presence_type,
                    floor=floor,
                    upper=upper,
                    coverage=coverage,
                    displayFloor=round(floor),
                    displayUpper=round(upper),
                    features=MatchFeatures(
                        skillsAndRole=FeatureScoreDetail(
                            weight=W_SKILLS, score=skill_score, known=skill_score is not None
                        ),
                        projectRelevance=FeatureScoreDetail(
                            weight=W_PROJECT, score=project_score, known=project_score is not None
                        ),
                        timing=FeatureScoreDetail(
                            weight=W_TIMING, score=timing_score, known=timing_score is not None
                        ),
                        preferences=FeatureScoreDetail(
                            weight=W_PREFS,
                            score=pref_score,
                            known=pref_score is not None,
                            knownWeight=pref_known_w,
                        ),
                        commonGround=FeatureScoreDetail(
                            weight=W_COMMON, score=common_score, known=common_score is not None
                        ),
                    ),
                    reasons=reasons,
                    whyNow=why_now,
                    commonGround=common_items,
                    evidenceIds=ev_ids,
                    hardUnknownFlags=hard_unknowns,
                    contactCategory=rec.contact.category,
                    contactTier=rec.contact.tier,
                )
            )

        eligible_results.sort(key=lambda r: (-r.floor, -r.coverage, r.affiliationId))
        total_eligible = len(eligible_results)
        return MatchesResponse(
            rankVersion=RANK_VERSION,
            mode=active_mode,  # type: ignore[arg-type]
            modeReason=mode_reason,
            catalogRelease=catalog_release,
            totalEligible=total_eligible,
            results=eligible_results[: req.filters.limit],
        )
