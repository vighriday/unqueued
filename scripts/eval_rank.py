"""Reproducible ranking & draft grounding evaluation suite across candidate profiles."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.catalog import AffiliationRecord, CatalogStore  # noqa: E402
from backend.config import Settings  # noqa: E402
from backend.drafts import evaluate_draft_claims, generate_grounded_draft  # noqa: E402
from backend.embeddings import FastEmbedRuntime  # noqa: E402
from backend.ranker import RankerService  # noqa: E402
from backend.schemas import (  # noqa: E402
    CandidatePreferences,
    CandidateProject,
    ConfirmedFacts,
    DraftRequest,
    DraftReviewRequest,
    MatchesRequest,
    MatchFilters,
    PreferenceClause,
)


def _eval_profiles() -> list[dict[str, Any]]:
    return [
        {
            "id": "prof_backend_finops",
            "label": "Backend / Distributed Data Systems",
            "expected_sectors": {"Fintech / FinOps", "Fintech / Identity", "Fintech / Lending", "Fintech / Payments"},
            "req": MatchesRequest(
                profileVersion=1,
                confirmedFacts=ConfirmedFacts(
                    skills=["Python", "FastAPI", "PostgreSQL", "Distributed Systems", "SQL"],
                    projects=[
                        CandidateProject(
                            id="p1",
                            title="Automated Ledger Reconciliation Engine",
                            summary="Built a Python and PostgreSQL pipeline automating multi-bank transaction matching and anomaly alerts.",
                        )
                    ],
                    institutions=[],
                    pastEmployers=[],
                    interests=["fintech", "finops", "data engineering"],
                    targetRoles=["Backend Engineer", "Software Engineer"],
                ),
                preferences=CandidatePreferences(
                    sector=PreferenceClause(value="Fintech", hard=False),
                    locationOrRemote=PreferenceClause(value="Hyderabad", hard=False),
                ),
                filters=MatchFilters(limit=5),
            ),
        },
        {
            "id": "prof_ai_infra",
            "label": "AI Infrastructure & Agent Tooling",
            "expected_sectors": {"AI / Developer Tools", "AI Cloud & Infrastructure", "Edge Cloud Infrastructure"},
            "req": MatchesRequest(
                profileVersion=1,
                confirmedFacts=ConfirmedFacts(
                    skills=["Python", "Kubernetes", "Rust", "TypeScript", "LLMs"],
                    projects=[
                        CandidateProject(
                            id="p2",
                            title="Low-Latency Model Routing Gateway",
                            summary="Implemented an inference proxy with token telemetry, fallback routing, and GPU workload scheduling.",
                        )
                    ],
                    institutions=[],
                    pastEmployers=[],
                    interests=["ai infrastructure", "developer tools", "cloud"],
                    targetRoles=["Founding Engineer", "AI Infrastructure Engineer"],
                ),
                preferences=CandidatePreferences(
                    sector=PreferenceClause(value="AI", hard=False),
                ),
                filters=MatchFilters(limit=5),
            ),
        },
        {
            "id": "prof_voice_speech",
            "label": "Voice AI & Real-Time Audio Systems",
            "expected_sectors": {"Voice & Speech AI", "Voice AI & Sales Workflows"},
            "req": MatchesRequest(
                profileVersion=1,
                confirmedFacts=ConfirmedFacts(
                    skills=["Python", "PyTorch", "WebRTC", "FastAPI", "Audio ML"],
                    projects=[
                        CandidateProject(
                            id="p3",
                            title="Vernacular Streaming Speech Synthesis Pipeline",
                            summary="Engineered real-time streaming TTS and multilingual ASR inference for Indian telephony agents.",
                        )
                    ],
                    institutions=[],
                    pastEmployers=[],
                    interests=["voice ai", "speech", "indian languages"],
                    targetRoles=["ML Engineer", "Founding Engineer"],
                ),
                preferences=CandidatePreferences(),
                filters=MatchFilters(limit=5),
            ),
        },
    ]


def _grade_result(item: Any, profile: dict[str, Any], rec: AffiliationRecord) -> int:
    """Deterministic relevance grading (0, 1, 2) by sector alignment and feature match."""
    sector_hit = rec.sector in profile["expected_sectors"]
    skill_score = item.features.skillsAndRole.score or 0.0
    proj_score = item.features.projectRelevance.score or 0.0
    if sector_hit and (skill_score >= 0.25 or proj_score >= 0.45):
        return 2
    if sector_hit or skill_score >= 0.25 or proj_score >= 0.48:
        return 1
    return 0


def _ndcg_at_k(grades: list[int], ideal_pool: list[int], k: int = 5) -> float | None:
    def dcg(vals: list[int]) -> float:
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(vals[:k]))

    ideal_sorted = sorted(ideal_pool, reverse=True)[:k]
    idcg = dcg(ideal_sorted)
    if idcg <= 0.0:
        return None
    return round(dcg(grades[:k]) / idcg, 4)


def run_evaluation(settings: Settings) -> dict[str, Any]:
    catalog = CatalogStore(settings)
    affiliations = catalog.list_active_affiliations()
    release = catalog.catalog_release()
    embeddings = FastEmbedRuntime(settings)
    ranker = RankerService(embeddings=embeddings)
    aff_by_id = {a.affiliation_id: a for a in affiliations}

    profiles = _eval_profiles()
    mode_results: dict[str, Any] = {}

    for mode_name, force_lexical, exact_tag_only in (
        ("hybrid_semantic", False, False),
        ("lexical", True, False),
        ("exact_tag_only", True, True),
    ):
        precisions: list[float] = []
        ndcgs: list[float] = []
        latencies_ms: list[float] = []

        for prof in profiles:
            req: MatchesRequest = prof["req"]
            if exact_tag_only:
                # Ablation: zero out projects to measure pure structured tag matching
                req = MatchesRequest(
                    profileVersion=req.profileVersion,
                    confirmedFacts=req.confirmedFacts.model_copy(update={"projects": []}),
                    preferences=req.preferences,
                    filters=req.filters,
                )

            t0 = time.perf_counter()
            if mode_name == "hybrid_semantic" and not embeddings.is_semantic_ready(release):
                continue
            resp = ranker.rank(req, affiliations, catalog_release=release, force_lexical=force_lexical)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            grades = [_grade_result(r, prof, aff_by_id[r.affiliationId]) for r in resp.results]
            rel_cnt = sum(1 for g in grades if g >= 1)
            precisions.append(rel_cnt / max(1, len(grades)))

            # Compute ideal pool across all affiliations for nDCG denominator
            all_req = req.model_copy(update={"filters": MatchFilters(limit=len(affiliations))})
            full_resp = ranker.rank(
                all_req, affiliations, catalog_release=release, force_lexical=force_lexical
            )
            ideal_pool = [_grade_result(r, prof, aff_by_id[r.affiliationId]) for r in full_resp.results]
            nd = _ndcg_at_k(grades, ideal_pool, k=5)
            if nd is not None:
                ndcgs.append(nd)

        if latencies_ms:
            mode_results[mode_name] = {
                "profiles_evaluated": len(profiles),
                "mean_precision_at_5": round(statistics.mean(precisions), 4),
                "mean_ndcg_at_5": round(statistics.mean(ndcgs), 4) if ndcgs else None,
                "warm_p95_ms": round(max(latencies_ms), 2),
                "warm_median_ms": round(statistics.median(latencies_ms), 2),
            }

    # Draft grounding audit across 5 drafts (3 angles + sparse + no-common-ground)
    draft_audits: list[dict[str, Any]] = []
    sample_affs = affiliations[:3]
    base_facts = profiles[0]["req"].confirmedFacts
    for idx, (rec, angle) in enumerate(
        [
            (sample_affs[0], "builder_proof_of_work"),
            (sample_affs[min(1, len(sample_affs) - 1)], "product_insight"),
            (sample_affs[min(2, len(sample_affs) - 1)], "direct_role_ask"),
            (sample_affs[0], "direct_role_ask"),
            (sample_affs[min(1, len(sample_affs) - 1)], "builder_proof_of_work"),
        ],
        start=1,
    ):
        facts_used = (
            ConfirmedFacts(skills=["Python"], projects=[], institutions=[], pastEmployers=[], interests=[], targetRoles=[])
            if idx == 4
            else base_facts
        )
        dreq = DraftRequest(
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            angle=angle,  # type: ignore[arg-type]
            candidateName="Aarav Mehta",
            confirmedFacts=facts_used,
        )
        draft = generate_grounded_draft(dreq, rec, catalog_release=release)
        # Verify unaltered draft passes 100% source-supported
        rev_ok = DraftReviewRequest(
            draftId=draft.draftId,
            revision=1,
            affiliationId=rec.affiliation_id,
            profileVersion=1,
            catalogRelease=release,
            subject=draft.subject,
            body=draft.body,
            generatedClaimMap=draft.claimMap,
            confirmedUserClauses=[],
            confirmedFacts=facts_used,
        )
        _, summary_ok = evaluate_draft_claims(rev_ok, catalog, rec)
        # Verify unconfirmed edit gets flagged unresolved
        edited_body = draft.body + "\n\nI scaled our cluster to 10 million requests per second."
        rev_edit = rev_ok.model_copy(update={"revision": 2, "body": edited_body})
        _, summary_edit = evaluate_draft_claims(rev_edit, catalog, rec)

        draft_audits.append(
            {
                "case": f"draft_{idx}_{rec.company_id}",
                "angle": angle,
                "word_count": draft.wordCount,
                "source_supported": summary_ok.sourceSupported,
                "unresolved_clean": summary_ok.unresolved,
                "unresolved_on_unconfirmed_edit": summary_edit.unresolved,
                "passed": summary_ok.unresolved == 0 and summary_edit.unresolved >= 1,
            }
        )

    # Synthetic scaling benchmark (N=100, N=1000) in lexical mode to isolate scorer overhead
    scale_bench: dict[str, float] = {}
    if affiliations:
        req0 = profiles[0]["req"].model_copy(update={"filters": MatchFilters(limit=10)})
        for target_n in (100, 1000):
            reps = (target_n // len(affiliations)) + 1
            pool_recs = [
                AffiliationRecord(
                    **{
                        **rec.__dict__,
                        "affiliation_id": f"{rec.affiliation_id}_syn_{i}",
                    }
                )
                for i in range(reps)
                for rec in affiliations
            ][:target_n]
            timings: list[float] = []
            for _ in range(10):
                t0 = time.perf_counter()
                ranker.rank(req0, pool_recs, catalog_release=release, force_lexical=True)
                timings.append((time.perf_counter() - t0) * 1000.0)
            timings.sort()
            scale_bench[f"n{target_n}_p95_ms"] = round(timings[-1], 2)
            scale_bench[f"n{target_n}_median_ms"] = round(statistics.median(timings), 2)

    return {
        "catalog_release": release,
        "affiliation_count": len(affiliations),
        "ranking_modes": mode_results,
        "draft_grounding_audit": draft_audits,
        "synthetic_scale_benchmark": scale_bench,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate hybrid ranking and draft grounding.")
    parser.add_argument("--json", action="store_true", help="Output compact JSON report.")
    parser.parse_args()

    settings = Settings.from_env()
    report = run_evaluation(settings)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
