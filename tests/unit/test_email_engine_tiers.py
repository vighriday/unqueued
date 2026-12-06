"""Tier decisions, receipts and public sanitization (fictional people and domains only)."""

from __future__ import annotations

import json

import pytest
from scripts.email_engine.patterns import Candidate
from scripts.email_engine.sources import Found
from scripts.email_engine.tiers import Decision, Receipt, decide, public_value

T = "2026-12-06"
DEV = "dev@acme.in"
ASHA = "asha.rao@acme.in"
PRESS = Found(DEV, "researcher_note", "https://acme.in/press", None)
HELLO = Found("hello@acme.in", "site_page", "https://acme.in/contact", None)
FORMAT = Candidate(ASHA, "{first}.{last}", "domain_format", 2)
PRIOR = Candidate("asha@acme.in", "{first}", "prior", 0)


def kinds(d: Decision) -> list[str]:
    return [r.kind for r in d.receipts]


def test_published_and_accepted_is_verified():
    d = decide([PRESS], [], [], {DEV: "accepted"}, False, T)
    assert (d.tier, d.category, d.best_address, d.mailbox_status) == (
        "verified",
        "published_named",
        DEV,
        "accepted",
    )
    assert kinds(d) == ["researcher_note", "mailbox_accepted"]  # keeps its publication receipt


def test_pattern_accepted_is_verified_but_unresolved_category():
    d = decide([], [], [FORMAT], {ASHA: "accepted"}, False, T)
    assert (d.tier, d.category, d.best_address) == ("verified", "unresolved", ASHA)
    assert kinds(d) == ["format_evidence", "mailbox_accepted"]
    assert d.receipts[0].label == "Address format learned from 2 other address(es) at this company"


def test_prior_accepted_on_a_real_server_is_verified():
    d = decide([], [], [PRIOR], {PRIOR.address: "accepted"}, False, T)
    assert (d.tier, d.category) == ("verified", "unresolved")
    assert "format_evidence" not in kinds(d)  # a prior is never evidence
    assert kinds(d) == ["format_prior", "mailbox_accepted"]  # but the trail says it was a guess
    assert d.receipts[0].label == "Common address pattern (not learned from this company)"


def test_accepted_candidate_beats_published_but_unconfirmed_address():
    d = decide([PRESS], [], [FORMAT], {DEV: "blocked", ASHA: "accepted"}, False, T)
    assert (d.tier, d.best_address) == ("verified", ASHA)


def test_catch_all_pattern_is_likely():
    d = decide([], [], [FORMAT], {ASHA: "catch_all"}, True, T)
    assert (d.tier, d.best_address, d.mailbox_status) == ("likely", ASHA, "catch_all")
    assert kinds(d) == ["format_evidence", "catch_all"]


def test_accepted_on_a_catch_all_server_is_never_verified():
    d = decide([], [], [FORMAT], {ASHA: "accepted"}, True, T)
    assert d.tier == "likely"
    d = decide([], [], [PRIOR], {PRIOR.address: "accepted"}, True, T)
    assert d.tier == "guess"
    d = decide([PRESS], [], [], {DEV: "accepted"}, True, T)
    assert d.tier == "published"


def test_catch_all_without_a_mailbox_entry_still_reports_catch_all():
    d = decide([], [], [FORMAT], {}, True, T)
    assert (d.tier, d.mailbox_status) == ("likely", "catch_all")


def test_blocked_pattern_is_likely():
    d = decide([], [], [FORMAT], {ASHA: "blocked"}, None, T)
    assert (d.tier, d.mailbox_status) == ("likely", "blocked")
    assert kinds(d) == ["format_evidence", "blocked"]


def test_prior_only_unverifiable_is_guess():
    for mailbox, catch_all in (({PRIOR.address: "catch_all"}, True), ({}, None)):
        d = decide([], [], [PRIOR], mailbox, catch_all, T)
        assert (d.tier, d.category) == ("guess", "unresolved")
        assert "format_evidence" not in kinds(d)
        assert kinds(d)[0] == "format_prior"


def test_prior_with_avatar_rises_to_likely_not_verified():
    d = decide([], [], [PRIOR], {PRIOR.address: "catch_all"}, True, T, {PRIOR.address: True})
    assert (d.tier, d.mailbox_status) == ("likely", "catch_all")
    assert kinds(d) == ["format_prior", "catch_all", "avatar"]
    assert d.receipts[-1].label == "A public profile picture is registered to this address"


@pytest.mark.parametrize("avatar", [{PRIOR.address: False}, {PRIOR.address: None}, {}, None])
def test_prior_without_a_positive_avatar_stays_guess(avatar):
    d = decide([], [], [PRIOR], {PRIOR.address: "blocked"}, None, T, avatar)
    assert d.tier == "guess" and "avatar" not in kinds(d)


def test_avatar_corroborates_a_format_candidate_without_changing_its_tier():
    d = decide([], [], [FORMAT], {ASHA: "blocked"}, None, T, {ASHA: True})
    assert d.tier == "likely" and kinds(d)[-1] == "avatar"


def test_avatar_never_makes_verified():
    d = decide([], [], [PRIOR], {PRIOR.address: "blocked"}, None, T, {PRIOR.address: True})
    assert d.tier != "verified"


def test_best_candidate_is_the_best_tier_then_list_order():
    other = Candidate("rao.asha@acme.in", "{last}.{first}", "prior", 0)
    d = decide([], [], [PRIOR, other], {}, None, T, {other.address: True})
    assert d.best_address == other.address  # the corroborated prior outranks a bare one
    d = decide([], [], [FORMAT, other], {}, None, T, {other.address: True})
    assert d.best_address == ASHA  # equal tier: the caller's ranking decides


def test_rejected_candidates_are_excluded():
    d = decide([], [], [FORMAT, PRIOR], {ASHA: "rejected"}, False, T)
    assert (d.tier, d.best_address) == ("guess", PRIOR.address)
    d = decide([], [], [FORMAT], {ASHA: "rejected"}, False, T)
    assert (d.tier, d.best_address) == ("none", None)


def test_published_beats_likely():
    d = decide([PRESS], [], [FORMAT], {DEV: "blocked", ASHA: "blocked"}, None, T)
    assert (d.tier, d.best_address, d.category) == ("published", DEV, "published_named")
    assert kinds(d) == ["researcher_note", "blocked"]


def test_published_unchecked_is_published_with_not_tested():
    d = decide([PRESS], [], [], {}, None, T)
    assert (d.tier, d.mailbox_status) == ("published", "not_tested")
    assert kinds(d) == ["researcher_note"]


def test_one_receipt_per_source_kind_for_a_published_address():
    found = [
        Found(DEV, "dmarc", "dns:acme.in", None),
        Found(DEV, "dmarc", "dns:acme.in", None),
        Found(DEV, "site_page", "https://acme.in/team", "Dev"),
    ]
    d = decide(found, [], [], {}, None, T)
    assert kinds(d) == ["dmarc", "site_page"]
    assert d.receipts[0].label == "Listed in the company's DMARC (email authentication) record"


def test_only_shared():
    d = decide([], [HELLO], [], {}, None, T)
    assert (d.tier, d.category, d.best_address) == ("shared", "published_shared", HELLO.address)
    assert kinds(d) == ["site_page"]


def test_shared_loses_to_a_guess():
    d = decide([], [HELLO], [PRIOR], {}, None, T)
    assert (d.tier, d.category, d.best_address) == ("guess", "published_shared", PRIOR.address)


def test_shared_route_the_server_rejected_does_not_count():
    d = decide([], [HELLO], [], {HELLO.address: "rejected"}, False, T)
    assert (d.tier, d.best_address, d.category, d.mailbox_status) == (
        "none",
        None,
        "unresolved",
        "not_tested",
    )
    other = Found("info@acme.in", "site_page", "https://acme.in/contact", None)
    d = decide([], [HELLO, other], [], {HELLO.address: "rejected"}, False, T)
    assert (d.tier, d.best_address, d.category) == ("shared", other.address, "published_shared")
    for mailbox in ({HELLO.address: "accepted"}, {}):
        d = decide([], [HELLO], [], mailbox, False, T)
        assert (d.tier, d.best_address) == ("shared", HELLO.address)


def test_published_rejected_is_stale():
    d = decide([PRESS], [], [], {DEV: "rejected"}, False, T)
    assert (d.tier, d.category, d.best_address, d.mailbox_status) == (
        "stale",
        "published_named",
        DEV,
        "rejected",
    )
    assert kinds(d) == ["researcher_note", "mailbox_rejected"]


def test_stale_only_when_the_sole_founder_address_was_rejected():
    other = Found("founder@acme.in", "site_page", "https://acme.in/team", None)
    d = decide([PRESS, other], [], [], {DEV: "rejected"}, False, T)
    assert (d.tier, d.best_address) == ("published", other.address)
    d = decide([PRESS], [], [PRIOR], {DEV: "rejected"}, False, T)
    assert (d.tier, d.best_address) == ("guess", PRIOR.address)


def test_nothing_usable():
    d = decide([], [], [], {}, None, T)
    assert (d.tier, d.best_address, d.category, d.mailbox_status, d.receipts) == (
        "none",
        None,
        "unresolved",
        "not_tested",
        [],
    )


def test_candidate_matching_a_published_address_is_not_double_counted():
    same = Candidate(DEV, "{first}", "domain_format", 1)
    d = decide([PRESS], [], [same], {DEV: "accepted"}, False, T)
    assert kinds(d) == ["researcher_note", "mailbox_accepted"]


def test_receipts_carry_the_observed_date_and_fixed_copy_only():
    scraped = Found(ASHA, "site_page", "https://acme.in/team", "Asha Rao")
    d = decide([scraped], [], [FORMAT], {ASHA: "accepted"}, False, T)
    assert {r.observed_at for r in d.receipts} == {T}
    for r in d.receipts:
        assert "@" not in r.label and "acme" not in r.label and "Asha" not in r.label


def test_public_value_has_no_address():
    d = decide([PRESS], [HELLO], [FORMAT], {DEV: "accepted"}, False, T)
    v = public_value(d, "valid_mx", T, "engine_v1")
    assert "@" not in json.dumps(v)
    assert v == {
        "category": "published_named",
        "dns_status": "valid_mx",
        "checked_at": T,
        "method": "engine_v1",
        "tier": "verified",
        "mailbox": "accepted",
        "receipts": [
            {
                "kind": "researcher_note",
                "label": d.receipts[0].label,
                "observedAt": T,
            },
            {"kind": "mailbox_accepted", "label": d.receipts[1].label, "observedAt": T},
        ],
    }


def test_public_value_rejects_leak():
    d = decide([PRESS], [], [], {DEV: "accepted"}, False, T)
    d.receipts.append(Receipt("site_page", "mail x@y.co", T))
    with pytest.raises(ValueError):
        public_value(d, "valid_mx", T, "engine_v1")


@pytest.mark.parametrize(
    "dns_status, checked_at, method",
    [("a@b.co", T, "m"), ("ok", "a@b.co", "m"), ("ok", T, "see a@b.co")],
)
def test_public_value_rejects_a_leak_in_any_field(dns_status, checked_at, method):
    d = decide([], [], [], {}, None, T)
    with pytest.raises(ValueError):
        public_value(d, dns_status, checked_at, method)


def test_public_value_rejects_a_leak_in_a_receipt_kind():
    d = decide([], [], [], {}, None, T)
    d.receipts.append(Receipt("x@y.co", "fine", T))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        public_value(d, "valid_mx", T, "engine_v1")


def test_every_candidate_rejected_is_reported_as_rejected_not_untested():
    mailbox = {ASHA: "rejected", PRIOR.address: "rejected"}
    d = decide([], [], [FORMAT, PRIOR], mailbox, False, T)
    assert (d.tier, d.best_address, d.category, d.mailbox_status) == (
        "none",
        None,
        "unresolved",
        "rejected",
    )
    assert kinds(d) == ["mailbox_rejected"]
    assert d.receipts[0].label == "The mail server said none of the likely addresses exist"
    v = public_value(d, "valid_mx", T, "engine_v1")
    assert (v["tier"], v["mailbox"]) == ("none", "rejected")
    assert [r["kind"] for r in v["receipts"]] == ["mailbox_rejected"]
    assert "@" not in json.dumps(v)


def test_rejected_candidates_explain_why_a_shared_route_is_shown():
    mailbox = {ASHA: "rejected", HELLO.address: "accepted"}
    d = decide([], [HELLO], [FORMAT], mailbox, False, T)
    assert (d.tier, d.best_address, d.category) == ("shared", HELLO.address, "published_shared")
    assert d.mailbox_status == "accepted"  # the route's own status
    assert kinds(d) == ["site_page", "mailbox_accepted", "mailbox_rejected"]
    assert d.receipts[-1].label == "The mail server said none of the likely addresses exist"
    assert "@" not in json.dumps(public_value(d, "valid_mx", T, "engine_v1"))


def test_no_rejected_claim_unless_the_server_rejected_every_candidate():
    # an unchecked candidate is still a candidate: tier guess, no claim about the server
    d = decide([], [HELLO], [FORMAT, PRIOR], {ASHA: "rejected"}, False, T)
    assert (d.tier, d.best_address) == ("guess", PRIOR.address)
    assert "mailbox_rejected" not in kinds(d)
    # no candidates at all: nothing was asked
    d = decide([], [HELLO], [], {}, False, T)
    assert (d.tier, "mailbox_rejected" in kinds(d)) == ("shared", False)
    d = decide([], [], [], {}, False, T)
    assert (d.mailbox_status, d.receipts) == ("not_tested", [])


def test_duplicate_shared_input_is_a_single_route():
    again = Found(HELLO.address, "site_page", "https://acme.in/about", None)
    note = Found(HELLO.address, "researcher_note", "https://example.com/x", None)
    d = decide([], [HELLO, again, note], [], {HELLO.address: "accepted"}, False, T)
    assert (d.tier, d.best_address) == ("shared", HELLO.address)
    assert kinds(d) == ["site_page", "researcher_note", "mailbox_accepted"]  # one receipt per kind


def test_format_prior_only_for_a_prior_candidate_and_never_for_a_published_address():
    assert "format_prior" not in kinds(decide([], [], [FORMAT], {ASHA: "accepted"}, False, T))
    same = Candidate(DEV, "{first}", "prior", 0)
    d = decide([PRESS], [], [same], {DEV: "accepted"}, False, T)
    assert kinds(d) == [
        "researcher_note",
        "mailbox_accepted",
    ]  # the address was published, not guessed
    d = decide([], [HELLO], [], {}, None, T)
    assert "format_prior" not in kinds(d)


def test_receipt_copy_does_not_blame_a_cause_or_call_agent_research_manual():
    d = decide([], [], [FORMAT], {ASHA: "blocked"}, None, T)
    assert (
        d.receipts[-1].label == "The mail server refused our check, so the mailbox is unconfirmed"
    )
    d = decide([PRESS], [], [], {}, None, T)
    assert d.receipts[0].label == "Found by researching public pages"


# --- alternate mail domain --------------------------------------------------------------------

ALT = Candidate("asha.rao@xtech.in", "{first}.{last}", "domain_format", 1)
MAIL_DOMAIN_LABEL = "The company's own pages publish email on a different domain from its website"


def test_mail_domain_receipt_is_fixed_copy_and_only_when_asked():
    plain = decide([], [], [FORMAT], {ASHA: "accepted"}, False, T)
    assert "mail_domain" not in kinds(plain)
    d = decide([], [], [FORMAT], {ASHA: "accepted"}, False, T, mail_domain=True)
    assert kinds(d) == ["mail_domain", "format_evidence", "mailbox_accepted"]  # context leads
    assert d.receipts[0].label == MAIL_DOMAIN_LABEL
    assert (d.tier, d.best_address) == (plain.tier, plain.best_address)  # context, never a tier
    v = public_value(d, "valid_mx", T, "engine_v1")
    assert "@" not in json.dumps(v) and "xtech" not in json.dumps(v)  # no domain name


def test_mail_domain_receipt_also_explains_a_company_with_nothing_usable():
    d = decide([], [], [], {}, None, T, mail_domain=True)
    assert (d.tier, kinds(d)) == ("none", ["mail_domain"])
    refused = {ASHA: "rejected", ALT.address: "rejected"}
    d = decide([], [], [FORMAT, ALT], refused, False, T, mail_domain=True)
    assert kinds(d) == ["mail_domain", "mailbox_rejected"]  # then the refused-all line


def test_an_accepted_address_at_the_alternate_domain_is_the_decisive_one():
    mailbox = {ASHA: "rejected", ALT.address: "accepted"}
    both = {"acme.in": False, "xtech.in": False}
    d = decide([], [], [FORMAT, ALT], mailbox, both, T, mail_domain=True)
    assert (d.tier, d.best_address, d.mailbox_status) == ("verified", ALT.address, "accepted")
    assert kinds(d) == ["mail_domain", "format_evidence", "mailbox_accepted"]


def test_catch_all_is_judged_per_mail_domain():
    # the website domain accepts everything, the alternate does not: only the alternate confirms
    mailbox = {ASHA: "catch_all", ALT.address: "accepted"}
    d = decide([], [], [FORMAT, ALT], mailbox, {"acme.in": True, "xtech.in": False}, T)
    assert (d.tier, d.best_address) == ("verified", ALT.address)
    # and the reverse: an accepted answer on a catch-all alternate confirms nothing
    d = decide([], [], [ALT], {ALT.address: "accepted"}, {"acme.in": False, "xtech.in": True}, T)
    assert d.tier == "likely"
    # an address with no answer takes its own domain's catch-all, not another's
    d = decide([], [], [FORMAT, ALT], {}, {"acme.in": False, "xtech.in": True}, T)
    assert d.mailbox_status == "not_tested" and d.best_address == FORMAT.address


def test_website_domain_wins_a_tier_tie_over_the_alternate():
    mailbox = {ASHA: "catch_all", ALT.address: "catch_all"}
    d = decide([], [], [FORMAT, ALT], mailbox, {"acme.in": True, "xtech.in": True}, T)
    assert (d.tier, d.best_address) == ("likely", ASHA)
