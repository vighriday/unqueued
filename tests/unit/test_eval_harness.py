"""Integrity of the ranking-evaluation labels and metric helpers."""

from __future__ import annotations

import csv
import json

import pytest
from backend.config import ROOT_DIR
from scripts.eval_rank import LABELS_PATH, eval_profiles, load_labels, ndcg_at_k, percentile


def _company_ids() -> set[str]:
    with (ROOT_DIR / "data" / "seed" / "companies.csv").open(encoding="utf-8", newline="") as fh:
        return {row["id"] for row in csv.DictReader(fh)}


def test_labels_cover_every_profile_and_reference_real_companies() -> None:
    raw = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    companies = _company_ids()
    assert {p["id"] for p in eval_profiles()} == set(raw["profiles"])
    for pid, spec in raw["profiles"].items():
        g2, g1 = set(spec["grade_2"]), set(spec["grade_1"])
        assert g2, pid
        assert not g2 & g1, f"{pid}: a company cannot hold two grades"
        assert (g2 | g1) <= companies, f"{pid}: unknown company ids {(g2 | g1) - companies}"
        assert spec["rationale"].strip()


def test_load_labels_grades_and_defaults() -> None:
    labels = load_labels()
    assert labels["prof_voice_speech"]["cmp_navana"] == 2
    assert labels["prof_voice_speech"]["cmp_saaslabs"] == 1
    assert "cmp_dodopayments" not in labels["prof_voice_speech"]


@pytest.mark.parametrize(
    ("grades", "pool", "expected"),
    [
        ([2, 2, 1, 0, 0], [2, 2, 1, 0, 0, 0], 1.0),
        ([0, 0, 0, 0, 0], [2, 1, 0], 0.0),
        ([0, 0, 0, 0, 0], [0, 0, 0], None),
    ],
)
def test_ndcg_at_k(grades: list[int], pool: list[int], expected: float | None) -> None:
    assert ndcg_at_k(grades, pool) == expected


def test_ndcg_rewards_better_ordering() -> None:
    pool = [2, 1, 1, 0, 0, 0]
    assert ndcg_at_k([2, 1, 1, 0, 0], pool) > ndcg_at_k([0, 1, 1, 0, 2], pool)


def test_percentile_uses_nearest_rank() -> None:
    values = [float(v) for v in range(1, 21)]
    assert percentile(values, 95) == 19.0
    assert percentile(values, 50) == 10.0
    assert percentile([7.0], 95) == 7.0
