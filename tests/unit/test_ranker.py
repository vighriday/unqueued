"""Hybrid 35/30/15/15/5 ranking invariants, unknown bounds, and semantic tests."""

from __future__ import annotations

import math
import random
from dataclasses import replace

import pytest
from backend.catalog import CatalogStore
from backend.config import Settings
from backend.embeddings import FastEmbedRuntime
from backend.ranker import (
    W_COMMON,
    W_PREFS,
    W_PROJECT,
    W_SKILLS,
    W_TIMING,
    RankerService,
    canonicalize_tag,
    compute_interval_bounds,
)
from backend.schemas import (
    CandidatePreferences,
    CandidateProject,
    ConfirmedFacts,
    MatchesRequest,
    MatchFilters,
    PreferenceClause,
)


def test_unknown_vs_explicit_mismatch_exact_bounds() -> None:
    # Known: skills=.8 (28), project=.6 (18), timing=1 (15), prefs=.5 (7.5); common_ground=None
    L1, U1, C1 = compute_interval_bounds(
        [(W_SKILLS, 0.8), (W_PROJECT, 0.6), (W_TIMING, 1.0), (W_PREFS, 0.5), (W_COMMON, None)]
    )
    assert (L1, U1, C1) == (68.5, 73.5, 95.0)

    # With project also unknown
    L2, U2, C2 = compute_interval_bounds(
        [(W_SKILLS, 0.8), (W_PROJECT, None), (W_TIMING, 1.0), (W_PREFS, 0.5), (W_COMMON, None)]
    )
    assert (L2, U2, C2) == (50.5, 85.5, 65.0)

    # Unknown vs explicit zero mismatch must have distinct coverage and upper bound
    L_unk, U_unk, C_unk = compute_interval_bounds(
        [(W_SKILLS, 1.0), (W_PROJECT, None), (W_TIMING, 1.0), (W_PREFS, 1.0), (W_COMMON, 1.0)]
    )
    L_zero, U_zero, C_zero = compute_interval_bounds(
        [(W_SKILLS, 1.0), (W_PROJECT, 0.0), (W_TIMING, 1.0), (W_PREFS, 1.0), (W_COMMON, 1.0)]
    )
    assert L_unk == L_zero == 70.0
    assert (U_unk, C_unk) == (100.0, 70.0)
    assert (U_zero, C_zero) == (70.0, 100.0)


def test_10000_randomized_interval_invariants() -> None:
    rng = random.Random(42)
    weights = [W_SKILLS, W_PROJECT, W_TIMING, W_PREFS, W_COMMON]
    for _ in range(10_000):
        comps = [
            (w, None if rng.random() < 0.35 else round(rng.uniform(0.0, 1.0), 6))
            for w in weights
        ]
        floor, upper, coverage = compute_interval_bounds(comps)
        assert math.isfinite(floor) and math.isfinite(upper) and math.isfinite(coverage)
        assert 0.0 <= floor <= upper <= 100.0
        assert 0.0 <= coverage <= 100.0
        assert abs(upper - min(100.0, floor + (100.0 - coverage))) < 1e-4


@pytest.mark.parametrize("bad_val", [float("nan"), float("inf"), float("-inf"), -0.01, 1.01])
def test_non_finite_or_out_of_range_rejected(bad_val: float) -> None:
    with pytest.raises(ValueError):
        compute_interval_bounds([(W_SKILLS, bad_val)])


def test_skill_alias_normalization() -> None:
    assert canonicalize_tag("JS") == "javascript"
    assert canonicalize_tag("Postgres") == "postgresql"
    assert canonicalize_tag("Py") == "python"
    assert canonicalize_tag("K8s") == "kubernetes"


def test_prestige_neutral_and_contact_neutral_ordering(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    base_affs = store.list_active_affiliations()
    release = store.catalog_release()
    ranker = RankerService(FastEmbedRuntime(isolated_settings))

    req = MatchesRequest(
        profileVersion=1,
        confirmedFacts=ConfirmedFacts(
            skills=["Python", "FastAPI", "PostgreSQL"],
            projects=[
                CandidateProject(
                    id="p1",
                    title="API Ledger Service",
                    summary="Built FastAPI and PostgreSQL financial pipeline.",
                )
            ],
            institutions=["Local State College"],
            pastEmployers=[],
            interests=["finops"],
            targetRoles=["Backend Engineer"],
        ),
        filters=MatchFilters(limit=54),
    )

    baseline = ranker.rank(req, base_affs, catalog_release=release, force_lexical=True)
    baseline_order = [(r.affiliationId, r.floor, r.upper, r.coverage) for r in baseline.results]

    # Counterfactual 1: Change non-matching founder institution prestige and contact category
    modified = []
    for rec in base_affs:
        new_bg = dict(rec.background)
        if "local state college" not in [str(x).lower() for x in new_bg.get("institutions", [])]:
            new_bg["institutions"] = ["Stanford University", "MIT"]
        new_contact = rec.contact.model_copy(
            update={"category": "published_named" if rec.contact.category == "unresolved" else "invalid"}
        )
        modified.append(replace(rec, background=new_bg, contact=new_contact))

    counterfactual = ranker.rank(req, modified, catalog_release=release, force_lexical=True)
    cf_order = [(r.affiliationId, r.floor, r.upper, r.coverage) for r in counterfactual.results]
    assert cf_order == baseline_order


def test_hard_preference_exclusion_vs_unknown_flag(isolated_settings: Settings) -> None:
    store = CatalogStore(isolated_settings)
    base_affs = store.list_active_affiliations()[:4]
    # Force one company to have stage=None and another to have stage="Growth"
    test_affs = [
        replace(base_affs[0], city="Hyderabad", stage=None),
        replace(base_affs[1], city="Hyderabad", stage="Growth"),
        replace(base_affs[2], city="Mumbai", stage="Seed"),
    ]
    ranker = RankerService(FastEmbedRuntime(isolated_settings))
    req = MatchesRequest(
        profileVersion=1,
        confirmedFacts=ConfirmedFacts(skills=["Python"]),
        preferences=CandidatePreferences(
            locationOrRemote=PreferenceClause(value="Hyderabad", hard=True),
            stage=PreferenceClause(value="Seed", hard=True),
        ),
        filters=MatchFilters(limit=10),
    )
    resp = ranker.rank(req, test_affs, catalog_release=store.catalog_release(), force_lexical=True)
    ids = [r.affiliationId for r in resp.results]
    # base_affs[2] excluded by hard city mismatch; base_affs[1] excluded by hard stage mismatch ("Growth" != "Seed")
    # base_affs[0] has stage=None -> kept eligible with explicit hardUnknownFlags warning!
    assert ids == [test_affs[0].affiliation_id]
    assert any("stage" in flag for flag in resp.results[0].hardUnknownFlags)


def test_real_fastembed_semantic_mode_produces_finite_ranked_results() -> None:
    settings = Settings.from_env()
    store = CatalogStore(settings)
    emb = FastEmbedRuntime(settings)
    release = store.catalog_release()
    assert emb.is_semantic_ready(release)

    ranker = RankerService(emb)
    req = MatchesRequest(
        profileVersion=1,
        confirmedFacts=ConfirmedFacts(
            skills=["Python", "FastAPI", "Kubernetes"],
            projects=[
                CandidateProject(
                    id="p_sem",
                    title="Inference Gateway Router",
                    summary="Built low-latency model gateway with routing, token accounting, and Kubernetes scheduling.",
                )
            ],
        ),
        filters=MatchFilters(limit=10),
    )
    resp = ranker.rank(req, store.list_active_affiliations(), catalog_release=release)
    assert resp.mode == "hybrid_semantic"
    assert len(resp.results) == 10
    for r in resp.results:
        assert math.isfinite(r.floor) and math.isfinite(r.upper) and math.isfinite(r.coverage)
        assert 0.0 <= r.floor <= r.upper <= 100.0
    # Verify sort invariant (-floor, -coverage, affiliationId)
    keys = [(-r.floor, -r.coverage, r.affiliationId) for r in resp.results]
    assert keys == sorted(keys)
