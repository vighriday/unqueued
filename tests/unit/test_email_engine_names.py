"""Founder-name parsing, address templates and local-part classification (fictional data only)."""

from __future__ import annotations

import pytest
from scripts.email_engine.names import (
    ROLE_LOCALS,
    SHARED_ROUTE_LOCALS,
    TEMPLATES,
    NameParts,
    classify_local,
    name_parts,
    render,
)


def test_name_parts_three_tokens():
    p = name_parts("Arjun Dev Malhotra")
    assert (p.first, p.last, p.middle) == ("arjun", "malhotra", ("dev",))


def test_name_parts_initial_is_dot_stripped():
    p = name_parts("R. Kumar")
    assert (p.first, p.last, p.middle) == ("r", "kumar", ())


def test_name_parts_single_token_has_no_last():
    assert name_parts("Tanvi") == NameParts(first="tanvi", last="", middle=())


def test_name_parts_folds_accents_and_case():
    p = name_parts("  JOSÉ  Núñez ")
    assert (p.first, p.last) == ("jose", "nunez")


@pytest.mark.parametrize("raw", ["", "   ", "...", "李"])
def test_name_parts_empty_or_unfoldable_does_not_crash(raw):
    assert name_parts(raw) == NameParts(first="", last="", middle=())


def test_render_first_dot_last():
    assert render("{first}.{last}", name_parts("Asha Rao")) == "asha.rao"


def test_render_initial_templates():
    p = name_parts("Asha Rao")
    assert render("{f}{last}", p) == "arao"
    assert render("{first}{l}", p) == "ashar"
    assert render("{last}.{first}", p) == "rao.asha"


def test_render_missing_last_is_none():
    assert render("{first}.{last}", name_parts("Tanvi")) is None
    assert render("{first}", name_parts("Tanvi")) == "tanvi"


def test_every_template_renders_for_full_name():
    p = name_parts("Asha Rao")
    assert all(render(t, p) for t in TEMPLATES)
    assert len({render(t, p) for t in TEMPLATES}) == len(TEMPLATES)


def test_classify_role():
    assert classify_local("founders", {}) == ("role", None, None)
    assert classify_local("No-Reply", {})[0] == "role"
    assert "grievance" in ROLE_LOCALS


def test_classify_known_person():
    known = {"aff_x": name_parts("Asha Rao")}
    assert classify_local("asha.rao", known) == ("person_known", "aff_x", "{first}.{last}")
    assert classify_local("ARao", known) == ("person_known", "aff_x", "{f}{last}")


def test_classify_known_person_prefers_first_template_on_ambiguity():
    # "ab" is both {first}{last} and {f}{last} for A. B.; first TEMPLATES entry wins.
    assert classify_local("ab", {"k": name_parts("A B")}) == ("person_known", "k", "{first}{last}")


def test_classify_shape():
    assert classify_local("meera.iyer", {})[0] == "person_shape"
    assert classify_local("meera_iyer", {})[0] == "person_shape"
    assert classify_local("meera", {})[0] == "person_shape"


def test_classify_other():
    for local in ("x", "ab", "a.b.c", "dev123", "meera-iyer", ""):
        assert classify_local(local, {}) == ("other", None, None), local


def test_role_words_beyond_the_first_list_are_roles_not_people():
    for local in (
        "help",
        "partnerships",
        "investors",
        "media",
        "billing",
        "enquiries",
        "postmaster",
        "it",
        "ops",
    ):
        assert classify_local(local, {}) == ("role", None, None), local


def test_only_outreach_roles_are_shared_routes():
    assert {
        "founders",
        "hello",
        "careers",
        "info",
        "help",
        "partnerships",
        "media",
    } <= SHARED_ROUTE_LOCALS
    for local in (
        "dmarc",
        "noreply",
        "security",
        "grievance",
        "billing",
        "abuse",
        "bimi",
        "devops",
        "mail",
    ):
        assert local in ROLE_LOCALS and local not in SHARED_ROUTE_LOCALS, local
    assert SHARED_ROUTE_LOCALS < ROLE_LOCALS


def test_dmarc_in_any_local_is_a_role():
    for local in ("dmarc", "dmarcreports", "dmarcerror", "reports.dmarc", "DMARC-agg"):
        assert classify_local(local, {}) == ("role", None, None), local


def test_department_words_are_roles_not_people():
    for local in ("builders", "contracts", "dpo", "infosec", "whistleblower", "partner", "talent"):
        assert classify_local(local, {}) == ("role", None, None), local
    for local in (
        "compliance",
        "recruiting",
        "payments",
        "invoices",
        "procurement",
        "audit",
        "soc",
    ):
        assert classify_local(local, {}) == ("role", None, None), local


def test_outreach_words_added_in_round_two_are_shared_routes():
    for local in ("connect", "people", "talent", "hiring", "general", "recruit", "recruiting"):
        assert local in SHARED_ROUTE_LOCALS, local
    for local in ("recruitment", "partner"):
        assert local in SHARED_ROUTE_LOCALS, local
    for local in ("builders", "contracts", "dpo", "infosec", "whistleblower", "hostmaster", "root"):
        assert local in ROLE_LOCALS and local not in SHARED_ROUTE_LOCALS, local
    for local in ("compliance", "payments", "orders", "invoices", "tax", "vendors", "sec", "audit"):
        assert local in ROLE_LOCALS and local not in SHARED_ROUTE_LOCALS, local
