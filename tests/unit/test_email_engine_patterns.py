"""Format inference, candidate addresses and leave-one-out accuracy (fictional data only)."""

from __future__ import annotations

import dataclasses
from collections import Counter

import pytest
from scripts.email_engine.names import NameParts, name_parts
from scripts.email_engine.patterns import (
    AccuracyReport,
    Candidate,
    candidates,
    domain_formats,
    leave_one_out,
    priors,
)
from scripts.email_engine.sources import Found, FoundKind

FALLBACK = ["{first}", "{first}.{last}", "{first}{last}", "{f}{last}"]


def _found(address: str, kind: FoundKind = "site_page") -> Found:
    return Found(address, kind, "https://acme.in/", None)


def test_domain_format_learned_from_known_person():
    finds = [Found("asha.rao@acme.in", "dmarc", "dns:acme.in", None)]
    counts = domain_formats(finds, {"a": name_parts("Asha Rao")})
    assert counts.most_common(1)[0][0] == "{first}.{last}"


def test_domain_formats_counts_known_and_shape_locals():
    finds = [_found("asha.rao@acme.in"), _found("dev_nair@acme.in"), _found("kiran@acme.in")]
    known = {"a": name_parts("Asha Rao"), "k": name_parts("Kiran Mehta")}
    counts = domain_formats(finds, known)
    assert counts == Counter({"{first}.{last}": 1, "{first}_{last}": 1, "{first}": 1})


def test_a_bare_word_nobody_owns_is_not_format_evidence():
    # builders@, connect@, quokka@: a department or a handle, not how this company names people
    finds = [_found("quokka@acme.in"), _found("zebra@acme.in")]
    assert domain_formats(finds, {"a": name_parts("Asha Rao")}) == Counter()
    # a two-token shape from someone unknown still shows the separator
    assert domain_formats([_found("jo.lane@acme.in")], {}) == Counter({"{first}.{last}": 1})
    assert domain_formats([_found("jo_lane@acme.in")], {}) == Counter({"{first}_{last}": 1})


def test_domain_formats_prefers_known_match_over_shape():
    # "ashrao" would also be a {first}{last}-shape token; the known person pins the template.
    counts = domain_formats([_found("asharao@acme.in")], {"a": name_parts("Asha Rao")})
    assert counts == Counter({"{first}{last}": 1})


def test_domain_formats_ignores_role_and_other_locals():
    finds = [_found("founders@acme.in"), _found("info@acme.in"), _found("a1b2@acme.in")]
    assert domain_formats(finds, {}) == Counter()


def test_domain_formats_ignores_foreign_domain_addresses():
    finds = [
        _found("asha.rao@acme.in"),
        _found("dev.nair@acme.in"),
        _found("kiran@elsewhere.example"),
    ]
    assert domain_formats(finds, {}) == Counter({"{first}.{last}": 2})


def test_domain_formats_counts_each_address_once():
    finds = [_found("kiran@acme.in"), _found("kiran@acme.in", "dmarc"), _found("Kiran@ACME.in")]
    assert domain_formats(finds, {"k": name_parts("Kiran Mehta")}) == Counter({"{first}": 1})


def test_domain_formats_empty():
    assert domain_formats([], {}) == Counter()


def test_candidates_prefer_domain_format():
    c = candidates(
        name_parts("Kiran Mehta"), "acme.in", Counter({"{first}.{last}": 1}), [("{first}", 0.6)]
    )
    assert c[0].address == "kiran.mehta@acme.in" and c[0].basis == "domain_format"
    assert c[0].template == "{first}.{last}" and c[0].evidence_count == 1
    assert c[1].address == "kiran@acme.in" and c[1].basis == "prior"


def test_candidates_order_domain_formats_by_count_then_priors():
    counts = Counter({"{first}{last}": 1, "{f}{last}": 3})
    c = candidates(name_parts("Kiran Mehta"), "acme.in", counts, [("{first}", 0.6)], k=3)
    assert [x.template for x in c] == ["{f}{last}", "{first}{last}", "{first}"]
    assert [x.basis for x in c] == ["domain_format", "domain_format", "prior"]
    assert [x.evidence_count for x in c][:2] == [3, 1]


def test_candidates_capped_and_deduped():
    out = candidates(name_parts("Dev Nair"), "x.ai", Counter(), priors({}))
    assert len(out) == 4
    assert len({c.address for c in out}) == 4


def test_candidates_dedupe_initial_first_name_and_still_fill_k():
    out = candidates(name_parts("R. Kumar"), "x.ai", Counter(), priors({}))
    # {first}{last} and {f}{last} both render rkumar@x.ai; only one survives.
    addresses = [c.address for c in out]
    assert len(addresses) == len(set(addresses))
    assert addresses.count("rkumar@x.ai") == 1
    assert len(out) == 4  # topped up beyond the four fallback templates


def test_candidates_single_token_name_skips_unrenderable_templates():
    out = candidates(name_parts("Tanvi"), "x.ai", Counter({"{first}.{last}": 2}), priors({}))
    assert [c.address for c in out] == ["tanvi@x.ai"]


def test_candidates_three_token_name_uses_first_and_last():
    out = candidates(name_parts("Arjun Dev Malhotra"), "x.ai", Counter(), priors({}))
    assert out[0].address == "arjun@x.ai"
    assert "arjun.malhotra@x.ai" in {c.address for c in out}


def test_candidates_empty_name_yields_nothing():
    assert candidates(NameParts("", "", ()), "x.ai", Counter(), priors({})) == []


def test_candidates_respects_k():
    assert len(candidates(name_parts("Dev Nair"), "x.ai", Counter(), priors({}), k=2)) == 2


def test_candidate_and_report_are_frozen():
    c = Candidate("a@x.ai", "{first}", "prior", 0)
    r = AccuracyReport(0, 0, 0, [])
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.address = "b@x.ai"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.n = 1  # type: ignore[misc]


def test_priors_exclude_heldout():
    formats = {"a.ai": Counter({"{first}": 1}), "b.ai": Counter({"{first}.{last}": 1})}
    assert priors(formats, exclude="a.ai")[0][0] == "{first}.{last}"


def test_priors_share_of_domains_by_top_template():
    formats = {
        "a.ai": Counter({"{first}": 3, "{first}.{last}": 1}),
        "b.ai": Counter({"{first}": 1}),
        "c.ai": Counter({"{first}.{last}": 2}),
        "d.ai": Counter(),  # nothing learned -> not a vote
    }
    assert priors(formats) == [("{first}", 2 / 3), ("{first}.{last}", 1 / 3)]


def test_priors_break_ties_by_template_order():
    formats = {
        "a.ai": Counter({"{f}{last}": 1}),
        "b.ai": Counter({"{first}{last}": 1}),
        "c.ai": Counter({"{first}.{last}": 1, "{first}": 1}),  # internal tie -> {first}
    }
    assert [t for t, _ in priors(formats)] == ["{first}", "{first}{last}", "{f}{last}"]


def test_priors_fallback_order_when_empty():
    assert [t for t, _ in priors({})] == FALLBACK
    only_heldout = {"a.ai": Counter({"{last}": 1})}
    assert [t for t, _ in priors(only_heldout, exclude="a.ai")] == FALLBACK


def test_leave_one_out_counts_nickname_miss():
    r = leave_one_out(
        [("acme.in", name_parts("Vikram Shah"), "vik@acme.in")],
        {"acme.in": Counter({"{first}": 1})},
    )
    assert (r.n, r.top1) == (1, 0)
    assert r.misses == ["vik@acme.in"]


def test_leave_one_out_learns_from_other_domains_only():
    formats = {
        "acme.in": Counter({"{first}.{last}": 1}),
        "beta.ai": Counter({"{first}.{last}": 1}),
        "gamma.ai": Counter({"{first}": 1}),
    }
    truth = [
        (
            "acme.in",
            name_parts("Asha Rao"),
            "asha.rao@acme.in",
        ),  # prior from beta/gamma: tie -> {first} first
        ("gamma.ai", name_parts("Dev Nair"), "dev.nair@gamma.ai"),  # prior from acme/beta
    ]
    r = leave_one_out(truth, formats)
    assert r == AccuracyReport(n=2, top1=1, top3=2, misses=["asha.rao@acme.in"])


def test_leave_one_out_does_not_peek_at_heldout_domain_counts():
    # With acme's own counts the answer would be dev.nair@; leaving it out falls back to {first}.
    formats = {"acme.in": Counter({"{first}.{last}": 5})}
    r = leave_one_out([("acme.in", name_parts("Dev Nair"), "dev.nair@acme.in")], formats)
    assert (r.n, r.top1, r.top3) == (1, 0, 1)


def test_leave_one_out_is_case_insensitive_on_address():
    r = leave_one_out([("acme.in", name_parts("Dev Nair"), "Dev@ACME.in")], {})
    assert (r.n, r.top1, r.top3, r.misses) == (1, 1, 1, [])


def test_leave_one_out_empty():
    assert leave_one_out([], {}) == AccuracyReport(n=0, top1=0, top3=0, misses=[])
