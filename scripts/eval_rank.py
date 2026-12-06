"""Reproducible ranking and draft-grounding evaluation.

Ranking quality is measured against hand-authored graded labels in
``data/eval/ranking_labels.json`` (written from company summaries and stack tags, not from
ranker output), so semantic, lexical and exact-tag modes are compared on equal footing.
"""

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
from backend.config import ROOT_DIR, Settings  # noqa: E402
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

LABELS_PATH = ROOT_DIR / "data" / "eval" / "ranking_labels.json"
TOP_K = 5
TIMING_REPEATS = 10


def _profile(
    pid: str,
    label: str,
    skills: list[str],
    project: tuple[str, str],
    interests: list[str],
    roles: list[str],
    preferences: CandidatePreferences | None = None,
) -> dict[str, Any]:
    title, summary = project
    return {
        "id": pid,
        "label": label,
        "req": MatchesRequest(
            profileVersion=1,
            confirmedFacts=ConfirmedFacts(
                skills=skills,
                projects=[CandidateProject(id=f"{pid}_p1", title=title, summary=summary)],
                interests=interests,
                targetRoles=roles,
            ),
            preferences=preferences or CandidatePreferences(),
            filters=MatchFilters(limit=TOP_K),
        ),
    }


def eval_profiles() -> list[dict[str, Any]]:
    return [
        _profile(
            "prof_backend_finops",
            "Backend / finance data systems",
            ["Python", "FastAPI", "PostgreSQL", "Distributed Systems", "SQL"],
            (
                "Automated Ledger Reconciliation Engine",
                "Built a Python and PostgreSQL pipeline automating multi-bank transaction "
                "matching and anomaly alerts.",
            ),
            ["fintech", "finops", "data engineering"],
            ["Backend Engineer", "Software Engineer"],
            CandidatePreferences(
                sector=PreferenceClause(value="Fintech", hard=False),
                locationOrRemote=PreferenceClause(value="Hyderabad", hard=False),
            ),
        ),
        _profile(
            "prof_ai_infra",
            "AI infrastructure & agent tooling",
            ["Python", "Kubernetes", "Rust", "TypeScript", "LLMs"],
            (
                "Low-Latency Model Routing Gateway",
                "Implemented an inference proxy with token telemetry, fallback routing, and GPU "
                "workload scheduling.",
            ),
            ["ai infrastructure", "developer tools", "cloud"],
            ["Founding Engineer", "AI Infrastructure Engineer"],
            CandidatePreferences(sector=PreferenceClause(value="AI", hard=False)),
        ),
        _profile(
            "prof_voice_speech",
            "Voice AI & real-time audio",
            ["Python", "PyTorch", "WebRTC", "FastAPI", "Audio ML"],
            (
                "Vernacular Streaming Speech Synthesis Pipeline",
                "Engineered real-time streaming TTS and multilingual ASR inference for Indian "
                "telephony agents.",
            ),
            ["voice ai", "speech", "indian languages"],
            ["ML Engineer", "Founding Engineer"],
        ),
        _profile(
            "prof_frontend_media",
            "Frontend & browser media",
            ["TypeScript", "React", "WebGL", "CSS"],
            (
                "Collaborative Timeline Editor",
                "Built a browser-based video timeline editor with GPU-accelerated previews and "
                "multiplayer cursors.",
            ),
            ["creative tools", "design systems"],
            ["Frontend Engineer", "Product Engineer"],
        ),
        _profile(
            "prof_climate_telemetry",
            "Climate & energy telemetry ML",
            ["Python", "Pandas", "SQL", "Time Series"],
            (
                "Solar Inverter Anomaly Detection",
                "Built an anomaly detection pipeline over solar inverter telemetry with "
                "forecasting-based alerts for energy assets.",
            ),
            ["climate tech", "energy", "iot"],
            ["Data Scientist", "ML Engineer"],
        ),
    ]


def load_labels(path: Path = LABELS_PATH) -> dict[str, dict[str, int]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    labels: dict[str, dict[str, int]] = {}
    for pid, spec in raw["profiles"].items():
        grades = {cid: 1 for cid in spec.get("grade_1", [])}
        grades.update({cid: 2 for cid in spec.get("grade_2", [])})
        labels[pid] = grades
    return labels


def ndcg_at_k(grades: list[int], ideal_pool: list[int], k: int = TOP_K) -> float | None:
    def dcg(vals: list[int]) -> float:
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(vals[:k]))

    idcg = dcg(sorted(ideal_pool, reverse=True)[:k])
    if idcg <= 0.0:
        return None
    return round(dcg(grades[:k]) / idcg, 4)


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(pct / 100 * len(ordered)) - 1))
    return ordered[idx]


def _rank_request(req: MatchesRequest, exact_tag_only: bool) -> MatchesRequest:
    if not exact_tag_only:
        return req
    # Ablation: drop projects so only structured tags, timing and preferences remain.
    return req.model_copy(
        update={"confirmedFacts": req.confirmedFacts.model_copy(update={"projects": []})}
    )


def evaluate_ranking(
    ranker: RankerService,
    embeddings: FastEmbedRuntime,
    affiliations: list[AffiliationRecord],
    release: str,
    labels: dict[str, dict[str, int]],
) -> dict[str, Any]:
    company_of = {a.affiliation_id: a.company_id for a in affiliations}
    results: dict[str, Any] = {}
    for mode, force_lexical, exact_tag in (
        ("hybrid_semantic", False, False),
        ("lexical", True, False),
        ("exact_tag_only", True, True),
    ):
        if mode == "hybrid_semantic" and not embeddings.is_semantic_ready(release):
            results[mode] = {"skipped": "semantic model or catalog vectors unavailable"}
            continue
        per_profile: list[dict[str, Any]] = []
        timings: list[float] = []
        for prof in eval_profiles():
            req = _rank_request(prof["req"], exact_tag)
            grades_for = labels[prof["id"]]
            ranker.rank(req, affiliations, catalog_release=release, force_lexical=force_lexical)
            for _ in range(TIMING_REPEATS):
                t0 = time.perf_counter()
                resp = ranker.rank(
                    req, affiliations, catalog_release=release, force_lexical=force_lexical
                )
                timings.append((time.perf_counter() - t0) * 1000.0)
            # Co-founders share a company label, so quality is scored over distinct companies
            # in ranked order (the UI groups founders by company the same way).
            full = ranker.rank(
                req.model_copy(update={"filters": MatchFilters(limit=100)}),
                affiliations,
                catalog_release=release,
                force_lexical=force_lexical,
            )
            ranked_companies: list[tuple[str, float]] = []
            for r in full.results:
                cid = company_of[r.affiliationId]
                if cid not in {c for c, _ in ranked_companies}:
                    ranked_companies.append((cid, r.floor))
            top = ranked_companies[:TOP_K]
            grades = [grades_for.get(cid, 0) for cid, _ in top]
            ideal_pool = [grades_for.get(cid, 0) for cid in set(company_of.values())]
            per_profile.append(
                {
                    "profile": prof["id"],
                    "mode": resp.mode,
                    "precision_at_5": round(sum(1 for g in grades if g >= 1) / TOP_K, 4),
                    "ndcg_at_5": ndcg_at_k(grades, ideal_pool),
                    "top5": [
                        {"company": cid, "grade": g, "floor": floor}
                        for (cid, floor), g in zip(top, grades, strict=True)
                    ],
                }
            )
        ndcgs = [p["ndcg_at_5"] for p in per_profile if p["ndcg_at_5"] is not None]
        results[mode] = {
            "profiles_evaluated": len(per_profile),
            "mean_precision_at_5": round(
                statistics.mean(p["precision_at_5"] for p in per_profile), 4
            ),
            "mean_ndcg_at_5": round(statistics.mean(ndcgs), 4) if ndcgs else None,
            "warm_median_ms": round(statistics.median(timings), 2),
            "warm_p95_ms": round(percentile(timings, 95), 2),
            "per_profile": per_profile,
        }
    return results


def audit_drafts(
    catalog: CatalogStore, affiliations: list[AffiliationRecord], release: str
) -> list[dict[str, Any]]:
    """Audit five drafts across different companies, angles and profile richness."""
    first_by_company: dict[str, AffiliationRecord] = {}
    for rec in affiliations:
        first_by_company.setdefault(rec.company_id, rec)
    picks = [
        ("cmp_bluecopa", "builder_proof_of_work", "rich"),
        ("cmp_spendflo", "product_insight", "rich"),
        ("cmp_neysa", "direct_role_ask", "rich"),
        ("cmp_freightify", "direct_role_ask", "sparse"),
        ("cmp_coulomb", "builder_proof_of_work", "rich"),
    ]
    rich = eval_profiles()[0]["req"].confirmedFacts
    sparse = ConfirmedFacts(skills=["Python"])
    audits: list[dict[str, Any]] = []
    for idx, (company_id, angle, richness) in enumerate(picks, start=1):
        rec = first_by_company.get(company_id) or affiliations[idx % len(affiliations)]
        facts = rich if richness == "rich" else sparse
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
        clean = DraftReviewRequest(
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
        )
        _, summary_clean = evaluate_draft_claims(clean, catalog, rec)
        injected = clean.model_copy(
            update={
                "revision": 2,
                "body": draft.body + "\n\nI scaled our cluster to 10 million requests per second.",
            }
        )
        _, summary_edit = evaluate_draft_claims(injected, catalog, rec)
        cited = sum(1 for c in draft.claimMap if c.evidenceIds or c.candidateFactIds)
        audits.append(
            {
                "case": f"draft_{idx}_{rec.company_id}",
                "angle": angle,
                "profile": richness,
                "word_count": draft.wordCount,
                "clauses": len(draft.claimMap),
                "clauses_with_sources": cited,
                "source_supported_segments": summary_clean.sourceSupported,
                "unresolved_clean": summary_clean.unresolved,
                "unresolved_on_unconfirmed_edit": summary_edit.unresolved,
                "passed": summary_clean.unresolved == 0
                and summary_edit.unresolved >= 1
                and 70 <= draft.wordCount <= 130,
            }
        )
    return audits


def scale_benchmark(
    ranker: RankerService, affiliations: list[AffiliationRecord], release: str
) -> dict[str, float]:
    """Scorer + sort latency on synthetic catalogs (lexical mode isolates scoring overhead)."""
    out: dict[str, float] = {}
    req = eval_profiles()[0]["req"].model_copy(update={"filters": MatchFilters(limit=10)})
    for target_n in (100, 1000):
        reps = target_n // len(affiliations) + 1
        pool = [
            AffiliationRecord(**{**rec.__dict__, "affiliation_id": f"{rec.affiliation_id}_syn_{i}"})
            for i in range(reps)
            for rec in affiliations
        ][:target_n]
        ranker.rank(req, pool, catalog_release=release, force_lexical=True)
        timings = []
        for _ in range(20):
            t0 = time.perf_counter()
            ranker.rank(req, pool, catalog_release=release, force_lexical=True)
            timings.append((time.perf_counter() - t0) * 1000.0)
        out[f"n{target_n}_median_ms"] = round(statistics.median(timings), 2)
        out[f"n{target_n}_p95_ms"] = round(percentile(timings, 95), 2)
    return out


def run_evaluation(settings: Settings) -> dict[str, Any]:
    catalog = CatalogStore(settings)
    affiliations = catalog.list_active_affiliations()
    release = catalog.catalog_release()
    embeddings = FastEmbedRuntime(settings)
    ranker = RankerService(embeddings=embeddings)
    labels = load_labels()
    return {
        "catalog_release": release,
        "affiliation_count": len(affiliations),
        "label_source": str(LABELS_PATH.relative_to(ROOT_DIR)).replace("\\", "/"),
        "ranking_modes": evaluate_ranking(ranker, embeddings, affiliations, release, labels),
        "draft_grounding_audit": audit_drafts(catalog, affiliations, release),
        "synthetic_scale_benchmark": scale_benchmark(ranker, affiliations, release),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Also write the JSON report to this path.")
    parser.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="Exit non-zero if any draft audit fails.",
    )
    args = parser.parse_args(argv)

    report = run_evaluation(Settings.from_env())
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8", newline="\n")
    if args.fail_on_regression and not all(a["passed"] for a in report["draft_grounding_audit"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
