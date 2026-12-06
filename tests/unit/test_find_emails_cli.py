"""Founder email engine CLI: tmp seed/private dirs, every network seam faked (fictional data only)."""

from __future__ import annotations

import csv
import io
import itertools
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from scripts import find_emails
from scripts.email_engine.names import name_parts
from scripts.email_engine.sources import Found
from scripts.find_emails import main, run_engine

T = "2026-12-06T10:00:00Z"
FMT = "%Y-%m-%dT%H:%M:%SZ"
OLD_VALUE = (
    '{"category": "unresolved", "dns_status": "valid_mx", '
    '"checked_at": "2026-12-05T16:20:00Z", "method": "official_site_and_dns_mx"}'
)

FOUNDERS = [
    ("asha", "Asha Rao"),
    ("dev", "Dev Menon"),
    ("ishan", "Ishan Bose"),
    ("meera", "Meera Iyer"),
    ("ravi", "Ravi Nair"),
    ("tara", "Tara Shah"),
    ("kiran", "Kiran Joshi"),
    ("nora", "Nora Kapoor"),
]
# founder -> company domain; acme has three founders, every other company one
DOMAINS = {
    "asha": "acme.in",
    "dev": "acme.in",
    "ishan": "acme.in",
    "meera": "catchy.ai",
    "ravi": "walled.com",
    "tara": "shared.io",
    "kiran": "stale.in",
    "nora": "hush.co",
}
MX = {
    "acme.in": "acme.l.google.com",
    "catchy.ai": "catchy.l.google.com",
    "walled.com": "walled.mail.protection.outlook.com",
    "shared.io": "shared.l.google.com",
    "stale.in": "stale.l.google.com",
    "hush.co": "hush.l.google.com",
}
PAGES = {
    "https://acme.in/contact": (
        '<a href="mailto:asha.rao@acme.in">Asha</a> <a href="mailto:dev.menon@acme.in">Dev</a>'
        ' <a href="mailto:hello@acme.in">Say hello</a>'
    ),
    "https://shared.io/contact": "<p>Write to info@shared.io</p>",
}
DNS = {("_dmarc.acme.in", "TXT"): ["v=DMARC1; p=none; rua=mailto:dmarc@acme.in"]}
# what each fake mail server accepts: a set of addresses, or "all" (a catch-all)
ACCEPTS = {
    "acme.l.google.com": {
        "asha.rao@acme.in",
        "dev.menon@acme.in",
        "ishan.bose@acme.in",
        "hello@acme.in",
    },
    "catchy.l.google.com": "all",
    "shared.l.google.com": {"info@shared.io"},
    "stale.l.google.com": set(),
    "hush.l.google.com": set(),
}
HEADERS = {
    "founders": "id,display_name",
    "affiliations": "id,founder_id,company_id,role,status,background_json",
    "companies": (
        "id,name,canonical_domain,city,india_presence_type,sector,stage,active_status,"
        "summary,selection_reason,skill_tags_json"
    ),
    "evidence": (
        "id,subject_type,subject_id,predicate,value_json,source_url,source_family,"
        "observed_at,published_at,expires_at,review_status,reuse_status"
    ),
}


def _csv(header: str, rows: list[list[str]]) -> str:
    out = io.StringIO(newline="")
    out.write(header + "\n")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def _write_seed(seed: Path, priv: Path) -> None:
    seed.mkdir(parents=True)
    priv.mkdir(parents=True)
    domains = sorted(set(DOMAINS.values()))
    evidence = [
        ["ev_cmp_acme_profile", "company", "cmp_acme", "company_profile", '{"summary": "x"}']
        + [
            "https://acme.in/about",
            "company_official",
            "2026-12-05T16:20:00Z",
            "",
            "2027-03-05T16:20:00Z",
        ]
        + ["reviewed", "official_public_paraphrase"]
    ]
    for fid, _ in FOUNDERS:
        evidence.append(
            [f"ev_aff_{fid}_contact", "affiliation", f"aff_{fid}", "contact_category", OLD_VALUE]
            + [f"https://{DOMAINS[fid]}/about", "company_official", "2026-12-05T16:20:00Z", ""]
            + ["2027-01-04T16:20:00Z", "reviewed", "official_public_paraphrase"]
        )
    (seed / "founders.csv").write_text(
        _csv(HEADERS["founders"], [[f"fnd_{f}", n] for f, n in FOUNDERS])
    )
    (seed / "affiliations.csv").write_text(
        _csv(
            HEADERS["affiliations"],
            [
                [
                    f"aff_{f}",
                    f"fnd_{f}",
                    f"cmp_{DOMAINS[f].split('.')[0]}",
                    "Co-Founder",
                    "current",
                    "{}",
                ]
                for f, _ in FOUNDERS
            ],
        )
    )
    (seed / "companies.csv").write_text(
        _csv(
            HEADERS["companies"],
            [
                [f"cmp_{d.split('.')[0]}", d.split(".")[0].title(), d, "Pune"] + [""] * 7
                for d in domains
            ],
        )
    )
    (seed / "evidence.csv").write_text(_csv(HEADERS["evidence"], evidence))
    (seed / "catalog_manifest.json").write_text(
        json.dumps({"release_id": "rel_test", "contact_audit_summary": {}}, indent=2) + "\n"
    )
    # one researcher note per kind: a person-named address (rejected by its server) and one off-domain
    (priv / "contact_notes.csv").write_text(
        "affiliation_id,address,source_url,minutes,note\n"
        "aff_kiran,kiran@stale.in,https://example.com/podcast,4.5,heard on a podcast\n"
        "aff_kiran,kiran.j@gmail.com,https://example.com/talk,1,off-domain\n"
    )


class Net:
    """Fake network seams that remember every call."""

    def __init__(self) -> None:
        self.fetched: list[str] = []
        self.connected: list[str] = []
        self.rcpts: list[str] = []

    def fetch(self, url: str):
        self.fetched.append(url)
        if url.startswith("https://gravatar.com/avatar/"):
            return 200, "", ""
        if url.endswith("/robots.txt"):
            return 404, "", ""
        return (200, "text/html", PAGES[url]) if url in PAGES else (404, "text/html", "")

    def resolve(self, name: str, rtype: str) -> list[str]:
        return DNS.get((name, rtype), [])

    def mx_lookup(self, domain: str) -> list[str]:
        return [MX[domain]] if domain in MX else []

    def smtp_factory(self, host: str):
        self.connected.append(host)
        if host not in ACCEPTS:
            raise ConnectionRefusedError("blocked")
        net, accepts = self, ACCEPTS[host]

        class Session:
            def ehlo(self, name):
                return 250, b"ok"

            def mail(self, sender):
                return 250, b"ok"

            def rcpt(self, addr):
                net.rcpts.append(addr)
                if accepts == "all" or addr in accepts:
                    return 250, b"2.1.5 OK"
                return 550, b"5.1.1 no such user"

            def quit(self):
                return 221, b"bye"

        return Session()

    def kw(self) -> dict:
        return dict(
            fetch=self.fetch,
            resolve=self.resolve,
            smtp_factory=self.smtp_factory,
            mx_lookup=self.mx_lookup,
            sleep=lambda s: None,
            dns_check=lambda domain, cache: "valid_mx",
            now=T,
        )


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch):
    monkeypatch.setattr(find_emails, "perf_counter", lambda: 0.0)


@pytest.fixture
def dirs(tmp_path):
    seed, priv = tmp_path / "seed", tmp_path / "private"
    _write_seed(seed, priv)
    return seed, priv


def _run(dirs, net=None, **kw):
    net = net or Net()
    return run_engine(*dirs, **{**net.kw(), **kw}), net


def _evidence(seed: Path) -> list[dict]:
    with (seed / "evidence.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _contact(seed: Path, fid: str) -> dict:
    row = next(r for r in _evidence(seed) if r["subject_id"] == f"aff_{fid}")
    return json.loads(row["value_json"])


# --- end to end -------------------------------------------------------------------------------


def test_end_to_end_fake_network(dirs):
    s, net = _run(dirs, update_seed=True)
    assert sum(s.tiers.values()) == s.attempted == 8
    assert s.tiers == {
        "verified": 3,  # asha, dev (published + accepted), ishan (pattern accepted)
        "published": 0,
        "likely": 2,  # meera (catch-all) and ravi (blocked), both with an avatar
        "guess": 0,
        "shared": 1,  # tara: only info@
        "none": 1,  # nora: every candidate rejected
        "stale": 1,  # kiran: his only address was rejected
    }
    assert s.found == 3
    assert {w["stage"]: w["resolved"] for w in s.waterfall} == {
        "published_site": 2,
        "published_dns": 0,
        "researcher_note": 1,
        "format_verified": 1,
        "format_likely": 2,
        "prior_guess": 0,
        "shared_only": 1,
        "none": 1,
    }
    assert s.mailbox == {
        "accepted": 4,
        "rejected": 1,
        "catch_all": 1,
        "blocked": 1,
        "not_tested": 1,
    }
    assert s.providers == {"google": 5, "microsoft": 1}
    assert (s.catch_all_domains, s.blocked_domains) == (1, 1)
    assert s.calibration == {
        "positive": "accepted",
        "negative": "rejected",
        "ambiguous": "catch_all",
    }
    assert s.cash_inr == 0
    assert s.manual_minutes_total == 5.5  # researcher-note minutes, off-domain note included
    gravatar = [u for u in net.fetched if "gravatar.com" in u]
    assert len(gravatar) == 2  # only the best candidate of the catch-all and the blocked domain
    assert len(net.connected) == s.smtp_sessions + 1  # walled.com refused the connection
    assert s.smtp_sessions == 7  # five domains plus the two calibration sessions
    assert not any("@" in str(v) for v in (s.tiers, s.waterfall, s.mailbox, s.calibration))


def test_published_and_pattern_receipts(dirs):
    _run(dirs, update_seed=True)
    seed = dirs[0]
    asha, ishan, meera, kiran = (_contact(seed, f) for f in ("asha", "ishan", "meera", "kiran"))
    assert (asha["tier"], asha["category"], asha["mailbox"]) == (
        "verified",
        "published_named",
        "accepted",
    )
    assert [r["kind"] for r in asha["receipts"]] == ["site_page", "mailbox_accepted"]
    assert (ishan["tier"], ishan["category"]) == ("verified", "published_shared")  # found by format
    assert [r["kind"] for r in ishan["receipts"]] == ["format_evidence", "mailbox_accepted"]
    assert (meera["tier"], meera["mailbox"]) == ("likely", "catch_all")
    assert (kiran["tier"], kiran["category"], kiran["mailbox"]) == (
        "stale",
        "published_named",
        "rejected",
    )
    assert all(v["method"] == "engine_v1" and v["dns_status"] == "valid_mx" for v in (asha, ishan))


def test_seed_rows_have_no_address(dirs):
    _run(dirs, update_seed=True)
    text = (dirs[0] / "evidence.csv").read_text(encoding="utf-8")
    assert "contact_category" in text
    assert "@" not in text  # not just the first contact row: the whole public file
    assert "@" not in (dirs[0] / "catalog_manifest.json").read_text(encoding="utf-8")


def test_private_findings_keep_full_addresses(dirs):
    s, _ = _run(dirs)
    raw = (dirs[1] / "email_findings.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    assert raw == json.dumps(data, sort_keys=True, indent=2) + "\n"
    assert data["affiliations"]["aff_asha"]["best_address"] == "asha.rao@acme.in"
    assert data["domains"]["acme.in"]["check"]["provider"] == "google"
    assert data["domains"]["acme.in"]["check"]["transcript"]  # the SMTP receipts
    assert data["ignored_notes"] == [
        "kiran.j@gmail.com"
    ]  # off-domain note: never checked, not lost
    assert data["affiliations"]["aff_ishan"]["candidates"][0]["address"] == "ishan.bose@acme.in"


def test_evidence_rows_change_only_the_contact_value_and_dates(dirs):
    seed = dirs[0]
    before = _evidence(seed)
    _run(dirs, update_seed=True)
    after = _evidence(seed)
    assert [r["id"] for r in after] == [r["id"] for r in before]
    assert after[0] == before[0]  # non-contact row untouched
    for old, new in zip(before[1:], after[1:], strict=True):
        same = ("id", "subject_id", "source_url", "source_family", "review_status", "reuse_status")
        assert all(old[k] == new[k] for k in same)
        assert new["observed_at"] == T
        assert datetime.strptime(new["expires_at"], FMT) - datetime.strptime(T, FMT) == timedelta(
            days=30
        )
        assert new["value_json"] == json.dumps(json.loads(new["value_json"]))  # plain dumps
    assert b"\r" not in (seed / "evidence.csv").read_bytes()


def test_without_update_seed_public_files_are_untouched(dirs):
    seed = dirs[0]
    before = {p.name: p.read_bytes() for p in seed.iterdir()}
    _run(dirs)
    assert {p.name: p.read_bytes() for p in seed.iterdir()} == before
    assert (dirs[1] / "email_findings.json").exists()


def test_idempotent(dirs):
    seed = dirs[0]
    _run(dirs, update_seed=True)
    first = {n: (seed / n).read_bytes() for n in ("evidence.csv", "catalog_manifest.json")}
    audit = (dirs[1] / "contact_audit.csv").read_bytes()
    _run(dirs, update_seed=True)
    assert {n: (seed / n).read_bytes() for n in first} == first
    assert (dirs[1] / "contact_audit.csv").read_bytes() == audit


def test_manifest_reconciles(dirs):
    s, _ = _run(dirs, update_seed=True)
    manifest = json.loads((dirs[0] / "catalog_manifest.json").read_text(encoding="utf-8"))
    a = manifest["contact_audit_summary"]
    assert a["attempted"] == s.attempted == 8
    assert a["published_named"] + a["published_shared"] + a["unresolved"] + a["invalid"] == 8
    assert (a["published_named"], a["published_shared"], a["unresolved"]) == (3, 2, 3)
    assert manifest["release_id"] == "rel_test"  # existing keys survive
    e = manifest["email_engine_summary"]
    assert list(e)[:3] == ["is_measured", "attempted", "tiers"]
    assert e["tiers"]["verified"] == 3 and e["found"] == 3 and e["smtp_sessions"] == 7
    assert e["median_automated_seconds"] == 0.0


def test_audit_csv_extends_the_old_columns(dirs):
    _run(dirs)
    with (dirs[1] / "contact_audit.csv").open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = {r["affiliation_id"]: r for r in reader}
    assert reader.fieldnames == [
        "affiliation_id", "founder_name", "company_name", "canonical_domain", "city", "source_url",
        "category", "observed_address", "dns_status", "checked_at", "minutes", "cash_inr",
        "failure_reason", "tier", "mailbox", "automated_seconds",
    ]  # fmt: skip
    asha, kiran, tara, nora = (rows[f"aff_{f}"] for f in ("asha", "kiran", "tara", "nora"))
    assert (asha["category"], asha["observed_address"], asha["tier"]) == (
        "published_named",
        "asha.rao@acme.in",
        "verified",
    )
    assert (asha["failure_reason"], asha["source_url"]) == ("", "https://acme.in/about")
    assert (kiran["tier"], kiran["mailbox"], kiran["minutes"]) == ("stale", "rejected", "5.5")
    assert (tara["category"], tara["observed_address"]) == ("published_shared", "info@shared.io")
    assert tara["failure_reason"] == "shared_route_only"
    assert (nora["tier"], nora["minutes"], nora["automated_seconds"]) == ("none", "1.2", "0.0")
    assert nora["failure_reason"] == "no_public_email_on_official_pages"


def test_automated_seconds_are_split_per_domain(dirs, monkeypatch):
    ticks = itertools.count(step=0.5)
    monkeypatch.setattr(find_emails, "perf_counter", lambda: next(ticks))
    s, _ = _run(dirs)
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert set(data["domains"]["acme.in"]["seconds"]) == {"crawl", "dns", "smtp", "avatar"}
    total = sum(data["domains"]["acme.in"]["seconds"].values())
    assert data["affiliations"]["aff_asha"]["automated_seconds"] == round(total / 3, 2) > 0
    assert s.median_automated_seconds > 0


# --- safety -----------------------------------------------------------------------------------


def test_suppressed_domain_never_checked(dirs):
    (dirs[1] / "suppress.txt").write_text("# removal requests\nHush.co\n\n")
    s, net = _run(dirs, update_seed=True)
    assert MX["hush.co"] not in net.connected
    assert not any("hush.co" in u for u in net.fetched)
    assert not any(a.endswith("@hush.co") for a in net.rcpts)
    nora = _contact(dirs[0], "nora")
    assert (nora["tier"], nora["mailbox"], nora["receipts"], nora["dns_status"]) == (
        "none", "not_tested", [], "not_checked",
    )  # fmt: skip
    assert s.tiers["none"] == 1 and sum(s.tiers.values()) == 8


def test_suppressed_address_removes_that_founder_everywhere(dirs):
    (dirs[1] / "suppress.txt").write_text("asha.rao@acme.in\nhello@acme.in\n")
    s, net = _run(dirs, update_seed=True)
    assert "asha.rao@acme.in" not in net.rcpts and "hello@acme.in" not in net.rcpts
    assert _contact(dirs[0], "asha")["tier"] == "none"
    assert _contact(dirs[0], "asha")["receipts"] == []
    assert _contact(dirs[0], "dev")["tier"] == "verified"  # the colleague is unaffected
    assert s.calibration["positive"] == "accepted"  # calibrated on info@, not the suppressed hello@
    assert "asha.rao@acme.in" not in (dirs[1] / "email_findings.json").read_text(encoding="utf-8")


def test_no_smtp_still_crawls_but_never_connects(dirs):
    s, net = _run(dirs, smtp=False)
    assert net.connected == [] and net.rcpts == []
    assert s.smtp_sessions == 0 and s.calibration is None
    assert s.mailbox["not_tested"] == s.attempted
    assert (
        s.tiers["verified"] == 0 and s.tiers["published"] == 3
    )  # asha, dev (published); kiran too
    assert s.providers == {"google": 5, "microsoft": 1}  # MX lookup is DNS, not a mail session
    assert any(u.startswith("https://acme.in") for u in net.fetched)


def test_offline_reuses_findings_and_makes_no_network_call(dirs):
    online, _ = _run(dirs, update_seed=True)
    saved = (dirs[0] / "evidence.csv").read_bytes()
    net = Net()
    off, _ = _run(dirs, net, offline=True, update_seed=True, now="2027-01-01T00:00:00Z")
    assert (net.fetched, net.connected, net.rcpts) == ([], [], [])
    assert off == online
    assert (dirs[0] / "evidence.csv").read_bytes() == saved  # observed_at stays the real check date


def test_offline_without_findings_uses_researcher_notes_only(dirs):
    s, net = _run(dirs, offline=True)
    assert (net.fetched, net.connected) == ([], [])
    assert s.tiers["published"] == 1 and s.tiers["verified"] == 0  # kiran's note
    assert s.smtp_sessions == 0 and s.calibration is None and s.providers == {}
    assert s.mailbox["not_tested"] == s.attempted


def test_main_offline_runs_on_given_dirs(dirs, capsys):
    seed, priv = dirs
    assert main(["--offline", "--seed-dir", str(seed), "--private-dir", str(priv)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["attempted"] == 8 and "@" not in json.dumps(out)
    assert (priv / "email_findings.json").exists()


# --- accuracy ---------------------------------------------------------------------------------


def test_accuracy_reports_with_and_without_colleagues(dirs):
    # truth: asha.rao and dev.menon (acme), kiran (stale); all three are founders
    s, _ = _run(dirs)
    assert s.accuracy == {"n": 3, "top1": 0, "top3": 3, "founder_n": 3, "founder_top1": 0}
    assert s.accuracy_with_colleagues == {
        "n": 3, "top1": 2, "top3": 3, "founder_n": 3, "founder_top1": 2,
    }  # fmt: skip
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert data["accuracy_misses"]["prior_only"] == [
        "asha.rao@acme.in", "dev.menon@acme.in", "kiran@stale.in",
    ]  # fmt: skip


# --- who owns an address ----------------------------------------------------------------------


def test_assign_maps_finds_to_founders_and_routes():
    people = {"aff_ishan": name_parts("Ishan Bose"), "aff_dev": name_parts("Dev Menon")}
    url = "https://acme.in/privacy"
    finds = [
        Found("ib@acme.in", "grievance_officer", url, "Name: Ishan Bose Designation"),
        Found("ishn.b@acme.in", "grievance_officer", url, "Please write to the officer"),  # prose
        Found("dev.menon@acme.in", "site_page", url, None),
        Found("hello@acme.in", "site_page", url, None),
        Found("anita.das@acme.in", "grievance_officer", url, "Anita Das"),  # someone else
        Found("who@mail.acme.in", "site_page", url, None),  # subdomain: not the company domain
    ]
    notes = [
        ("aff_dev", Found("vish@acme.in", "researcher_note", url, None)),  # nickname listed for him
        ("aff_dev", Found("careers@acme.in", "researcher_note", url, None)),
        ("aff_dev", Found("dev@gmail.com", "researcher_note", url, None)),
    ]
    roster = find_emails._assign("acme.in", people, finds, notes)
    addrs = lambda fs: [f.address for f in fs]  # noqa: E731
    assert addrs(roster.published["aff_ishan"]) == ["ib@acme.in"]  # fuzzy name beside the address
    assert addrs(roster.published["aff_dev"]) == ["dev.menon@acme.in", "vish@acme.in"]
    assert addrs(roster.shared) == ["hello@acme.in", "careers@acme.in"]
    assert "ishn.b@acme.in" in addrs(roster.finds)  # still evidence for the domain's format ...
    assert "ishn.b@acme.in" not in [a for fs in roster.published.values() for a in addrs(fs)]
    assert sorted(p.first for k, p in roster.known.items() if k.startswith("x:")) == ["anita"]
    assert not any("gmail" in a or "mail.acme" in a for a in addrs(roster.finds))
