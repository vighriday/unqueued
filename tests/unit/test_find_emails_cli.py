"""Founder email engine CLI: tmp seed/private dirs, every network seam faked (fictional data only)."""

from __future__ import annotations

import csv
import io
import itertools
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from scripts import find_emails
from scripts.email_engine.names import name_parts
from scripts.email_engine.sources import Found
from scripts.email_engine.tiers import Decision, Receipt
from scripts.email_engine.verify import MIN_GAP_S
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
    "crowd.io": "crowd.l.google.com",
}
PAGES = {
    "https://acme.in/contact": (
        '<a href="mailto:asha.rao@acme.in">Asha</a> <a href="mailto:dev.menon@acme.in">Dev</a>'
        ' <a href="mailto:hello@acme.in">Say hello</a> <a href="mailto:billing@acme.in">Billing</a>'
        " Our designer anita.das@acme.in"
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
        "dv@acme.in",
    },
    "catchy.l.google.com": "all",
    "shared.l.google.com": {"info@shared.io"},
    "stale.l.google.com": set(),
    "hush.l.google.com": set(),
    "crowd.l.google.com": set(),
}
NOTES = (
    "affiliation_id,address,source_url,minutes,note\n"
    "aff_kiran,kiran@stale.in,https://example.com/podcast,4.5,heard on a podcast\n"
    "aff_kiran,kiran.j@gmail.com,https://example.com/talk,1,off-domain\n"
    "aff_dev,dv@acme.in,https://example.com/talk2,2,his nickname\n"
)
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


def _write_seed(
    seed: Path, priv: Path, founders=FOUNDERS, domain_of=DOMAINS, notes: str = NOTES
) -> None:
    seed.mkdir(parents=True)
    priv.mkdir(parents=True)
    domains = sorted(set(domain_of.values()))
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
    for fid, _ in founders:
        evidence.append(
            [f"ev_aff_{fid}_contact", "affiliation", f"aff_{fid}", "contact_category", OLD_VALUE]
            + [f"https://{domain_of[fid]}/about", "company_official", "2026-12-05T16:20:00Z", ""]
            + ["2027-01-04T16:20:00Z", "reviewed", "official_public_paraphrase"]
        )
    (seed / "founders.csv").write_text(
        _csv(HEADERS["founders"], [[f"fnd_{f}", n] for f, n in founders])
    )
    (seed / "affiliations.csv").write_text(
        _csv(
            HEADERS["affiliations"],
            [
                [
                    f"aff_{f}",
                    f"fnd_{f}",
                    f"cmp_{domain_of[f].split('.')[0]}",
                    "Co-Founder",
                    "current",
                    "{}",
                ]
                for f, _ in founders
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
    # researcher notes: a person-named address its server rejects, an off-domain one, a nickname
    (priv / "contact_notes.csv").write_text(notes)


class Net:
    """Fake network seams that remember every call."""

    def __init__(self) -> None:
        self.fetched: list[str] = []
        self.connected: list[str] = []
        self.rcpts: list[str] = []
        self.by_host: dict[str, list[str]] = {}
        self.events: list[tuple] = []  # ("connect", host) and ("sleep", seconds), in order
        self.mx_asked: list[str] = []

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
        self.mx_asked.append(domain)
        return [MX[domain]] if domain in MX else []

    def smtp_factory(self, host: str):
        self.connected.append(host)
        self.events.append(("connect", host))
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
                net.by_host.setdefault(host, []).append(addr)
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
            sleep=lambda s: self.events.append(("sleep", s)),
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
        "format_likely": 0,
        "avatar_likely": 2,  # both candidates are prior-only: the profile picture lifted them
        "prior_guess": 0,
        "shared_only": 1,
        "none": 1,
    }
    assert s.mailbox == {
        "accepted": 4,
        "rejected": 2,  # kiran's published address, and nora: the server refused every candidate
        "catch_all": 1,
        "blocked": 1,
        "not_tested": 0,
    }
    assert s.providers == {"google": 5, "microsoft": 1}
    assert (s.catch_all_domains, s.blocked_domains) == (1, 1)
    assert s.calibration == {
        "positive": "accepted",
        "negative": "rejected",
        "ambiguous": "catch_all",
    }
    assert s.cash_inr == 0
    assert s.manual_minutes_total == 7.5  # researcher-note minutes, off-domain note included
    gravatar = [u for u in net.fetched if "gravatar.com" in u]
    assert len(gravatar) == 2  # only the best candidate of the catch-all and the blocked domain
    assert len(net.connected) == s.smtp_sessions + 1  # walled.com refused the connection
    assert s.smtp_sessions == 5  # one per reachable domain: calibration reuses them
    assert max(Counter(net.connected).values()) == 1  # never two sessions to one host
    assert not {"dmarc@acme.in", "billing@acme.in", "anita.das@acme.in"} & set(net.rcpts)
    assert not any("@" in str(v) for v in (s.tiers, s.waterfall, s.mailbox, s.calibration))


def test_refused_candidates_are_rejected_not_untested_and_shared_routes_listed_once(dirs):
    with (dirs[1] / "contact_notes.csv").open("a") as f:  # the same route again, as a note
        f.write("aff_tara,info@shared.io,https://example.com/talk3,1,also in a talk\n")
    _run(dirs, update_seed=True)
    nora, tara = _contact(dirs[0], "nora"), _contact(dirs[0], "tara")
    assert (nora["tier"], nora["mailbox"]) == ("none", "rejected")
    assert [r["kind"] for r in nora["receipts"]] == ["mailbox_rejected"]
    assert nora["receipts"][0]["label"] == "The mail server said none of the likely addresses exist"
    assert (tara["tier"], tara["mailbox"]) == ("shared", "accepted")  # info@'s own status
    assert [r["kind"] for r in tara["receipts"]] == [
        "site_page",
        "researcher_note",
        "mailbox_accepted",
        "mailbox_rejected",
    ]
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert data["affiliations"]["aff_tara"]["shared"] == ["info@shared.io"]
    assert "@" not in json.dumps([nora, tara])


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
    assert e["tiers"]["verified"] == 3 and e["found"] == 3 and e["smtp_sessions"] == 5
    assert e["median_automated_seconds"] == 0.0
    assert e["baseline"] == {
        "found": 2,
        "attempted": 54,
        "method": "manual check of official pages",
        "date": "2026-12-05",
    }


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
    assert rows["aff_dev"]["minutes"] == "2.0"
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
    assert s.tiers["published"] == 2 and s.tiers["verified"] == 0  # kiran's and dev's notes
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
    # truth: asha.rao and dev.menon, plus dev's nickname dv@ (a founder address no template makes:
    # a miss by design). kiran@stale.in is out: its server said the mailbox does not exist.
    s, _ = _run(dirs)
    assert s.accuracy == {"n": 3, "top1": 0, "top3": 2, "founder_n": 3, "founder_top1": 0}
    assert s.accuracy_with_colleagues == {
        "n": 3, "top1": 2, "top3": 2, "founder_n": 3, "founder_top1": 2,
    }  # fmt: skip
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert data["accuracy_misses"]["prior_only"] == [
        "asha.rao@acme.in", "dev.menon@acme.in", "dv@acme.in",
    ]  # fmt: skip
    assert data["accuracy_misses"]["with_colleagues"] == ["dv@acme.in"]


def test_unmapped_person_shapes_are_listed_for_review(dirs):
    _run(dirs)
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert data["unmapped_person_shapes"] == ["anita.das@acme.in"]


# --- limits -----------------------------------------------------------------------------------


def test_gap_between_sessions_and_rcpt_cap_per_host(tmp_path):
    founders = [
        ("p1", "Anil Kumar"),
        ("p2", "Bina Shah"),
        ("p3", "Chetan Rao"),
        ("p4", "Divya Menon"),
    ]
    seed, priv = tmp_path / "seed", tmp_path / "private"
    _write_seed(seed, priv, founders, dict.fromkeys(("p1", "p2", "p3", "p4"), "crowd.io"), "")
    s, net = _run((seed, priv))
    assert len(net.by_host["crowd.l.google.com"]) == 10  # 16 candidates, capped: probe + 9
    assert s.tiers["guess"] == 4 and s.smtp_sessions == 1


def test_three_seconds_between_sessions_through_run_engine(dirs):
    _, net = _run(dirs)
    kinds = [e[0] for e in net.events]
    assert kinds == ["connect", "sleep"] * 5 + ["connect"]  # six domains: a gap before 2nd..6th
    assert {e for e in net.events if e[0] == "sleep"} == {("sleep", MIN_GAP_S)}
    assert MIN_GAP_S >= 3.0


def test_automated_seconds_leave_out_the_throttle_wait(dirs, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(find_emails, "perf_counter", lambda: clock[0])
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds

    s, _ = _run(dirs, sleep=sleep)
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert sum(slept) == 5 * MIN_GAP_S
    assert all(d["seconds"]["smtp"] == 0.0 for d in data["domains"].values())
    assert s.median_automated_seconds == 0.0


# --- warnings and the last guard --------------------------------------------------------------


def test_notes_for_unknown_affiliations_warn_but_do_not_fail(dirs, capsys):
    with (dirs[1] / "contact_notes.csv").open("a") as f:
        f.write("aff_ghost,ghost@acme.in,https://example.com,9,typo in the id\n")
    s, _ = _run(dirs)
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert len(data["warnings"]) == 1 and "aff_ghost" in data["warnings"][0]
    assert "@" not in data["warnings"][0]
    assert "aff_ghost" in capsys.readouterr().err
    assert s.manual_minutes_total == 7.5  # the ghost's 9 minutes belong to nobody


def test_researcher_note_without_a_source_url_is_not_a_find(dirs, capsys):
    with (dirs[1] / "contact_notes.csv").open("a") as f:
        f.write("aff_tara,tara@shared.io,,3,no link kept\n")
    s, _ = _run(dirs, update_seed=True)
    tara = _contact(dirs[0], "tara")
    assert tara["tier"] == "shared" and "researcher_note" not in {
        r["kind"] for r in tara["receipts"]
    }
    data = json.loads((dirs[1] / "email_findings.json").read_text(encoding="utf-8"))
    assert data["affiliations"]["aff_tara"]["published"] == []
    assert len(data["warnings"]) == 1 and "source_url" in data["warnings"][0]
    assert "aff_tara" in data["warnings"][0] and "@" not in data["warnings"][0]
    assert "source_url" in capsys.readouterr().err
    assert s.manual_minutes_total == 10.5  # the three minutes were still spent


def test_stage_names_what_lifted_a_likely_founder():
    def likely(*kinds):
        receipts = [Receipt(k, "x", T) for k in kinds]
        return Decision("likely", "a@acme.in", "unresolved", "catch_all", receipts)

    assert (
        find_emails._stage(likely("format_evidence", "catch_all", "avatar"), []) == "format_likely"
    )
    assert find_emails._stage(likely("format_prior", "catch_all", "avatar"), []) == "avatar_likely"
    labels = dict(find_emails.STAGES)
    assert labels["avatar_likely"] == "Pattern guess backed by a public profile picture"
    # a prior-pattern guess can reach this stage too, so it claims only what the server said
    assert labels["format_verified"] == "Mailbox confirmed by the company's mail server"
    assert labels["researcher_note"] == "Found by researching public pages"
    order = [s for s, _ in find_emails.STAGES]
    assert order.index("format_likely") < order.index("avatar_likely") < order.index("prior_guess")


def test_manifest_guard_refuses_an_address_and_writes_nothing_public(dirs, monkeypatch):
    before = {p.name: p.read_bytes() for p in dirs[0].iterdir()}
    labelled = tuple((st, f"{label} (mail us@x.co)") for st, label in find_emails.STAGES)
    monkeypatch.setattr(find_emails, "STAGES", labelled)
    with pytest.raises(ValueError, match="address"):
        _run(dirs, update_seed=True)
    assert {p.name: p.read_bytes() for p in dirs[0].iterdir()} == before
    with pytest.raises(ValueError):
        find_emails._assert_no_address({"calibration": {"positive": "a@b.co"}})
    find_emails._assert_no_address({"tiers": {"verified": 1}})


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
        Found("dmarc@acme.in", "dmarc", url, None),  # a role word, but not an outreach route
        Found("billing@acme.in", "site_page", url, None),
        Found("dmarcreports@acme.in", "site_page", url, None),  # "dmarc" anywhere: a role
        Found("connect@acme.in", "site_page", url, None),  # an outreach route
    ]
    notes = [
        ("aff_dev", Found("vish@acme.in", "researcher_note", url, None)),  # nickname listed for him
        ("aff_dev", Found("careers@acme.in", "researcher_note", url, None)),
        ("aff_dev", Found("dev@gmail.com", "researcher_note", url, None)),
        ("aff_dev", Found("partnerships@acme.in", "researcher_note", url, None)),
        (
            "aff_dev",
            Found("dv.menon@acme.in", "researcher_note", url, None),
        ),  # nickname, two tokens
    ]
    roster = find_emails._assign("acme.in", people, finds, notes)
    addrs = lambda fs: [f.address for f in fs]  # noqa: E731
    assert addrs(roster.published["aff_ishan"]) == ["ib@acme.in"]  # fuzzy name beside the address
    assert addrs(roster.published["aff_dev"]) == [
        "dev.menon@acme.in",
        "vish@acme.in",
        "dv.menon@acme.in",
    ]
    # a nickname stays his published address, but only a template-made address is format evidence
    assert "vish@acme.in" not in addrs(roster.finds)
    assert "dv.menon@acme.in" not in addrs(roster.finds)
    assert "dev.menon@acme.in" in addrs(roster.finds)
    assert addrs(roster.shared) == [
        "hello@acme.in",
        "connect@acme.in",
        "careers@acme.in",
        "partnerships@acme.in",
    ]
    assert "dmarcreports@acme.in" not in addrs(roster.shared) + roster.unmapped
    assert "dmarc@acme.in" not in addrs(roster.shared) + addrs(roster.published["aff_dev"])
    assert roster.unmapped == ["ishn.b@acme.in"]  # a person's shape, nobody's name: for review
    assert "ishn.b@acme.in" in addrs(roster.finds)  # still evidence for the domain's format ...
    assert "ishn.b@acme.in" not in [a for fs in roster.published.values() for a in addrs(fs)]
    assert sorted(p.first for k, p in roster.known.items() if k.startswith("x:")) == ["anita"]
    assert not any("gmail" in a or "mail.acme" in a for a in addrs(roster.finds))


def test_unmapped_single_words_are_not_format_evidence_through_run_engine(tmp_path, monkeypatch):
    founders = [("p1", "Mina Das"), ("p2", "Raj Soni")]
    seed, priv = tmp_path / "seed", tmp_path / "private"
    _write_seed(seed, priv, founders, {"p1": "solo.io", "p2": "pair.io"}, "")
    monkeypatch.setitem(PAGES, "https://solo.io/contact", "<p>quokka@solo.io</p>")
    monkeypatch.setitem(PAGES, "https://pair.io/contact", "<p>jo.lane@pair.io</p>")
    _run((seed, priv), smtp=False)
    data = json.loads((priv / "email_findings.json").read_text(encoding="utf-8"))
    solo = data["affiliations"]["aff_p1"]["candidates"]
    pair = data["affiliations"]["aff_p2"]["candidates"]
    assert {c["basis"] for c in solo} == {"prior"}  # a bare handle taught nothing
    assert (pair[0]["basis"], pair[0]["address"]) == ("domain_format", "raj.soni@pair.io")
    assert data["affiliations"]["aff_p1"]["tier"] == "guess"
    assert data["affiliations"]["aff_p2"]["tier"] == "likely"
    assert "quokka@solo.io" in data["unmapped_person_shapes"]  # still listed for review


# --- alternate mail domain --------------------------------------------------------------------

ZETA_PAGE = (
    # an outside firm (EU representative) listed first: it has MX but is not zeta's mail
    "<p>EU representative: privacy@lexrep.law. "
    'Press <a href="mailto:pr@zetatech.in">pr</a>, our CTO lee.park@zetatech.in. '
    "Ping zeta.team@gmail.com or o9@o1.ingest.sentry.io</p>"
)


@pytest.fixture
def alt(tmp_path, monkeypatch):
    """zeta.ai (website) publishes mail on zetatech.in; plain.io is an ordinary company."""
    seed, priv = tmp_path / "seed", tmp_path / "private"
    domain_of = {"mina": "zeta.ai", "raj": "plain.io"}
    _write_seed(seed, priv, [("mina", "Mina Das"), ("raj", "Raj Soni")], domain_of, "")
    monkeypatch.setitem(PAGES, "https://zeta.ai/contact", ZETA_PAGE)
    for domain, host in (
        ("zeta.ai", "zeta.l.google.com"),
        ("zetatech.in", "zetatech.l.google.com"),
        ("lexrep.law", "lexrep.mail.protection.outlook.com"),
        ("plain.io", "plain.l.google.com"),
    ):
        monkeypatch.setitem(MX, domain, host)
    monkeypatch.setitem(ACCEPTS, "zeta.l.google.com", set())
    monkeypatch.setitem(ACCEPTS, "zetatech.l.google.com", {"mina.das@zetatech.in"})
    monkeypatch.setitem(ACCEPTS, "plain.l.google.com", set())
    return seed, priv


def _findings(priv: Path) -> dict:
    return json.loads((priv / "email_findings.json").read_text(encoding="utf-8"))


def test_alternate_mail_domain_is_found_checked_and_decides_the_tier(alt):
    s, net = _run(alt, update_seed=True)
    data = _findings(alt[1])
    assert data["domains"]["zeta.ai"]["alternates"] == [
        {"domain": "zetatech.in", "source_url": "https://zeta.ai/contact"}
    ]
    assert data["domains"]["plain.io"]["alternates"] == []
    mina = data["affiliations"]["aff_mina"]
    assert (mina["tier"], mina["best_address"]) == ("verified", "mina.das@zetatech.in")
    cands = [c["address"] for c in mina["candidates"]]
    assert [a.rpartition("@")[2] for a in cands] == ["zeta.ai"] * 4 + ["zetatech.in"] * 4
    assert cands[4] == "mina.das@zetatech.in"  # learned from lee.park@: first.last
    assert mina["candidates"][4]["basis"] == "domain_format"
    assert s.tiers["verified"] == 1 and s.smtp_sessions == 3  # website, alternate, plain.io
    # one session per mail domain, each asked only about its own addresses
    assert sorted(net.connected) == [
        "plain.l.google.com",
        "zeta.l.google.com",
        "zetatech.l.google.com",
    ]
    assert all(a.endswith("@zeta.ai") for a in net.by_host["zeta.l.google.com"])
    assert all(a.endswith("@zetatech.in") for a in net.by_host["zetatech.l.google.com"])
    assert "pr@zetatech.in" not in net.rcpts  # a role address is never a candidate
    assert {"gmail.com", "o1.ingest.sentry.io"}.isdisjoint(net.mx_asked)  # never even looked up


def test_alternate_domain_receipt_is_public_without_a_domain_name(alt):
    _run(alt, update_seed=True)
    mina, raj = _contact(alt[0], "mina"), _contact(alt[0], "raj")
    assert [r["kind"] for r in mina["receipts"]] == [
        "mail_domain",
        "format_evidence",
        "mailbox_accepted",
    ]
    assert mina["receipts"][0]["label"] == (
        "The company's own pages publish email on a different domain from its website"
    )
    assert "mail_domain" not in {r["kind"] for r in raj["receipts"]}
    public = (alt[0] / "evidence.csv").read_text(encoding="utf-8")
    manifest = (alt[0] / "catalog_manifest.json").read_text(encoding="utf-8")
    assert "@" not in public + manifest and "zetatech" not in public + manifest


def test_mail_domain_receipt_marks_every_founder_of_a_company_with_an_alternate(alt, monkeypatch):
    # the best address is at the website domain, yet the company still has an alternate
    monkeypatch.setitem(ACCEPTS, "zeta.l.google.com", {"mina.das@zeta.ai"})
    monkeypatch.setitem(ACCEPTS, "zetatech.l.google.com", set())
    _run(alt, update_seed=True)
    mina = _contact(alt[0], "mina")
    assert mina["tier"] == "verified"
    assert [r["kind"] for r in mina["receipts"]][0] == "mail_domain"
    assert _findings(alt[1])["affiliations"]["aff_mina"]["best_address"] == "mina.das@zeta.ai"


def test_every_session_keeps_the_gap_and_the_alternate_is_asked_after_the_website(alt):
    _, net = _run(alt)
    assert [e[0] for e in net.events] == ["connect", "sleep", "connect", "sleep", "connect"]
    hosts = [e[1] for e in net.events if e[0] == "connect"]
    assert hosts.index("zeta.l.google.com") < hosts.index("zetatech.l.google.com")


def test_at_most_two_alternates_mx_required_first_seen(alt, monkeypatch):
    page = "x@zetanomx.example a@zetaa.io b@zetab.io c@zetac.io hi@plain.io"
    monkeypatch.setitem(PAGES, "https://zeta.ai/contact", page)
    for d in ("zetaa.io", "zetab.io", "zetac.io"):
        monkeypatch.setitem(MX, d, f"{d}.l.google.com")
    _, net = _run(alt)
    found = _findings(alt[1])["domains"]["zeta.ai"]["alternates"]
    assert [a["domain"] for a in found] == ["zetaa.io", "zetab.io"]
    assert "zetac.io" not in net.mx_asked  # the cap stops the lookups too
    assert net.mx_asked.count("zetanomx.example") == 1
    assert "plain.io" not in [
        a["domain"] for a in found
    ]  # another catalog company, its own session


def test_free_mail_and_vendors_never_make_an_alternate(alt, monkeypatch):
    page = "a@gmail.com b@o1.ingest.sentry.io c@2x.png d@mail.zendesk.com sprite.svg@xtech.in"
    monkeypatch.setitem(PAGES, "https://zeta.ai/contact", page)
    _, net = _run(alt, update_seed=True)
    assert _findings(alt[1])["domains"]["zeta.ai"]["alternates"] == []
    gone = {"gmail.com", "o1.ingest.sentry.io", "2x.png", "mail.zendesk.com", "xtech.in"}
    assert gone.isdisjoint(net.mx_asked)  # never even looked up
    assert "mail_domain" not in {r["kind"] for r in _contact(alt[0], "mina")["receipts"]}


def test_two_companies_never_share_an_alternate_session(alt, monkeypatch):
    # both pages name plainzeta.in (it carries both names): the first company in domain order
    # keeps it, one session in all
    monkeypatch.setitem(PAGES, "https://plain.io/contact", "mail us: sam.roy@plainzeta.in")
    monkeypatch.setitem(PAGES, "https://zeta.ai/contact", ZETA_PAGE + " ops: kai.lim@plainzeta.in")
    monkeypatch.setitem(MX, "plainzeta.in", "plainzeta.l.google.com")
    monkeypatch.setitem(ACCEPTS, "plainzeta.l.google.com", set())
    _, net = _run(alt)
    doms = _findings(alt[1])["domains"]
    assert [a["domain"] for a in doms["plain.io"]["alternates"]] == ["plainzeta.in"]
    assert [a["domain"] for a in doms["zeta.ai"]["alternates"]] == ["zetatech.in"]
    assert net.connected.count("plainzeta.l.google.com") == 1


def test_suppressed_alternate_domain_is_never_touched(alt):
    (alt[1] / "suppress.txt").write_text("zetatech.in\n")
    _, net = _run(alt, update_seed=True)
    assert "zetatech.in" not in net.mx_asked and "zetatech.l.google.com" not in net.connected
    assert _findings(alt[1])["domains"]["zeta.ai"]["alternates"] == []
    assert "mail_domain" not in {r["kind"] for r in _contact(alt[0], "mina")["receipts"]}


def test_suppressed_address_at_the_alternate_teaches_nothing_and_is_forgotten(alt):
    (alt[1] / "suppress.txt").write_text("lee.park@zetatech.in\n")
    _, net = _run(alt)
    text = (alt[1] / "email_findings.json").read_text(encoding="utf-8")
    assert "lee.park@zetatech.in" not in text and "lee.park@zetatech.in" not in net.rcpts
    mina = _findings(alt[1])["affiliations"]["aff_mina"]
    assert {c["basis"] for c in mina["candidates"] if c["address"].endswith("@zetatech.in")} == {
        "prior"
    }  # no format was learned from the suppressed address
    assert (mina["tier"], mina["best_address"]) == ("verified", "mina.das@zetatech.in")  # by prior


def test_a_suppressed_founder_loses_the_alternate_address_too(alt):
    (alt[1] / "suppress.txt").write_text("mina.das@zetatech.in\n")
    _run(alt, update_seed=True)
    assert _contact(alt[0], "mina")["tier"] == "none"
    assert "mina.das" not in (alt[1] / "email_findings.json").read_text(encoding="utf-8")


def test_a_founder_suppressed_at_the_website_loses_her_off_site_address_as_well(alt, monkeypatch):
    page = ZETA_PAGE + " Mina: mina.das@zetatech.in"
    monkeypatch.setitem(PAGES, "https://zeta.ai/contact", page)
    (alt[1] / "suppress.txt").write_text("mina.das@zeta.ai\n")
    _, net = _run(alt, update_seed=True)
    assert _contact(alt[0], "mina")["tier"] == "none"
    assert "mina.das" not in (alt[1] / "email_findings.json").read_text(encoding="utf-8")
    assert not any(a.startswith("mina") for a in net.rcpts)


def test_no_smtp_finds_the_alternate_but_opens_no_session(alt):
    s, net = _run(alt, smtp=False)
    assert net.connected == [] and s.smtp_sessions == 0
    data = _findings(alt[1])
    assert [a["domain"] for a in data["domains"]["zeta.ai"]["alternates"]] == ["zetatech.in"]
    assert data["affiliations"]["aff_mina"]["tier"] == "likely"  # format evidence, untested


def test_offline_restores_the_alternates_and_their_sessions(alt):
    online, _ = _run(alt, update_seed=True)
    saved = (alt[0] / "evidence.csv").read_bytes()
    net = Net()
    off, _ = _run(alt, net, offline=True, update_seed=True, now="2027-01-01T00:00:00Z")
    assert (net.fetched, net.connected, net.mx_asked) == ([], [], [])
    assert off == online and (alt[0] / "evidence.csv").read_bytes() == saved
    assert _findings(alt[1])["domains"]["zeta.ai"]["alt_checks"]["zetatech.in"]["results"]


def test_findings_written_before_alternates_existed_still_load(alt):
    _run(alt)
    path = alt[1] / "email_findings.json"
    data = _findings(alt[1])
    for run in data["domains"].values():
        for key in ("offsite", "alternates", "alt_checks"):
            del run[key]
    path.write_text(json.dumps(data), encoding="utf-8")
    net = Net()
    _run(alt, net, offline=True, update_seed=True)
    assert "mail_domain" not in {r["kind"] for r in _contact(alt[0], "mina")["receipts"]}
    assert net.connected == []


# --- --recheck --------------------------------------------------------------------------------

T2 = "2026-12-07T09:00:00Z"


class _Stop(Exception):
    pass


def _lines(path: Path, *skip: str) -> list[str]:
    """The file's lines, minus those mentioning any of ``skip`` (the rechecked rows)."""
    return [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if not any(s in line for s in skip)
    ]


def _recording(net: Net) -> dict[str, list[str]]:
    """Every seam a run can reach, noting which domain each call was about."""
    seen: dict[str, list[str]] = {"resolve": [], "dns_check": []}

    def resolve(name, rtype):
        seen["resolve"].append(name)
        return net.resolve(name, rtype)

    def dns_check(domain, cache):
        seen["dns_check"].append(domain)
        return "valid_mx"

    return {"resolve": resolve, "dns_check": dns_check, "seen": seen}  # type: ignore[dict-item]


def test_recheck_touches_only_the_listed_domain_and_leaves_every_other_row_identical(dirs):
    seed, priv = dirs
    first, _ = _run(dirs, update_seed=True)
    evidence = _lines(seed / "evidence.csv", "aff_asha", "aff_dev", "aff_ishan")
    audit = _lines(priv / "contact_audit.csv", "aff_asha", "aff_dev", "aff_ishan")
    before = _findings(priv)

    net = Net()
    rec = _recording(net)
    seen = rec.pop("seen")
    again, _ = _run(dirs, net, recheck={"acme.in"}, update_seed=True, now=T2, **rec)

    # network only for acme.in: no page, DNS name, MX lookup, mail session or RCPT elsewhere
    assert {u.split("/")[2] for u in net.fetched} == {"acme.in"}
    assert all(n.endswith("acme.in") for n in seen["resolve"]) and seen["dns_check"] == ["acme.in"]
    assert set(net.mx_asked) == {"acme.in"}
    assert net.connected == ["acme.l.google.com"]
    assert net.rcpts and all(a.endswith("@acme.in") for a in net.rcpts)
    # every other company's rows are byte-identical, and so is the combined summary
    assert _lines(seed / "evidence.csv", "aff_asha", "aff_dev", "aff_ishan") == evidence
    assert _lines(priv / "contact_audit.csv", "aff_asha", "aff_dev", "aff_ishan") == audit
    assert again == first
    after = _findings(priv)
    assert set(after) == set(before) and set(after["domains"]) == set(before["domains"])
    for d, run in after["domains"].items():
        assert run["checked_at"] == (T2 if d == "acme.in" else T)  # others keep their real date
        if d != "acme.in":
            assert run == before["domains"][d]
    assert _contact(seed, "asha")["checked_at"] == T2
    assert _contact(seed, "meera")["checked_at"] == T


def test_recheck_of_a_domain_never_touches_the_others_even_without_smtp(dirs):
    _run(dirs)
    net = Net()
    _run(dirs, net, recheck={"catchy.ai"}, smtp=False)
    assert {u.split("/")[2] for u in net.fetched} == {"catchy.ai"}  # no gravatar without a session
    assert net.connected == [] and set(net.mx_asked) == {"catchy.ai"}


def test_recheck_of_an_alternate_company_leaves_a_cached_company_with_its_alternate(alt):
    _run(alt, update_seed=True)
    mina = _lines(alt[0] / "evidence.csv", "aff_raj")
    before = _findings(alt[1])["domains"]["zeta.ai"]
    net = Net()
    _run(alt, net, recheck={"plain.io"}, update_seed=True, now=T2)
    assert net.connected == ["plain.l.google.com"]
    assert _lines(alt[0] / "evidence.csv", "aff_raj") == mina  # mina: alternate and receipt kept
    assert "mail_domain" in {r["kind"] for r in _contact(alt[0], "mina")["receipts"]}
    assert _findings(alt[1])["domains"]["zeta.ai"] == before


def test_recheck_of_the_alternate_company_asks_the_website_then_the_alternate(alt):
    _run(alt, update_seed=True)
    net = Net()
    _run(alt, net, recheck={"zeta.ai"}, update_seed=True, now=T2)
    assert net.connected == ["zeta.l.google.com", "zetatech.l.google.com"]
    assert _contact(alt[0], "raj")["checked_at"] == T


def test_a_cached_alternate_is_not_claimed_again_by_a_rechecked_company(alt, monkeypatch):
    _run(alt)  # zeta.ai holds zetatech.in
    monkeypatch.setitem(PAGES, "https://plain.io/contact", "mail us: sam.roy@zetatech.in")
    net = Net()
    _run(alt, net, recheck={"plain.io"})
    assert _findings(alt[1])["domains"]["plain.io"]["alternates"] == []
    assert net.connected == ["plain.l.google.com"]  # never a second session to zetatech.in


def test_recheck_without_saved_findings_treats_the_rest_like_offline(dirs):
    net = Net()
    s, _ = _run(dirs, net, recheck={"acme.in"})
    assert {u.split("/")[2] for u in net.fetched} == {"acme.in"}
    assert s.attempted == 8 and sum(s.tiers.values()) == 8  # still one row per founder


def test_recheck_of_an_unknown_or_suppressed_domain_does_nothing_and_says_so(dirs, capsys):
    (dirs[1] / "suppress.txt").write_text("hush.co\n")
    net = Net()
    _run(dirs, net, recheck={"nope.io", "hush.co"})
    assert net.fetched == [] and net.connected == [] and net.mx_asked == []
    data = _findings(dirs[1])
    assert len(data["warnings"]) == 1 and "nope.io" in data["warnings"][0]
    assert "nope.io" in capsys.readouterr().err


def test_offline_wins_over_recheck(dirs):
    _run(dirs)
    net = Net()
    _run(dirs, net, offline=True, recheck={"acme.in"})
    assert (net.fetched, net.connected, net.mx_asked) == ([], [], [])


def test_main_parses_recheck_into_a_set_of_domains(dirs, monkeypatch):
    seen: dict = {}

    def fake(*args, **kw):
        seen.update(kw)
        raise _Stop

    monkeypatch.setattr(find_emails, "run_engine", fake)
    base = ["--seed-dir", str(dirs[0]), "--private-dir", str(dirs[1])]
    with pytest.raises(_Stop):
        main(["--recheck", " Acme.in, hush.co ,", *base])
    assert seen["recheck"] == {"acme.in", "hush.co"} and seen["offline"] is False
    with pytest.raises(_Stop):
        main(base)
    assert seen["recheck"] is None  # no flag: every company goes to the network, as before
    with pytest.raises(SystemExit):
        main(["--recheck", " , ", *base])  # nothing listed is an error, not a silent no-op


@pytest.fixture
def prior_world(tmp_path, monkeypatch):
    """xeno.ai teaches nothing yet; yank.io's founder is verified through a prior-only 4th guess."""
    seed, priv = tmp_path / "seed", tmp_path / "private"
    domain_of = {"lena": "xeno.ai", "raj": "yank.io"}
    _write_seed(seed, priv, [("lena", "Lena Park"), ("raj", "Raj Soni")], domain_of, "")
    for domain, accepts in (("xeno.ai", set()), ("yank.io", {"rsoni@yank.io"})):
        host = f"{domain.split('.')[0]}.l.google.com"
        monkeypatch.setitem(MX, domain, host)
        monkeypatch.setitem(ACCEPTS, host, accepts)
    return seed, priv


def test_recheck_never_moves_a_company_outside_the_list_even_when_priors_would(
    prior_world, monkeypatch
):
    seed, priv = prior_world
    _run(prior_world, update_seed=True)
    raj = _findings(priv)["affiliations"]["aff_raj"]
    assert (raj["tier"], raj["best_address"]) == ("verified", "rsoni@yank.io")
    assert [c["basis"] for c in raj["candidates"]] == ["prior"] * 4  # the 4th: {f}{last}
    evidence, audit = (
        _lines(seed / "evidence.csv", "aff_lena"),
        _lines(priv / "contact_audit.csv", "aff_lena"),
    )
    domains = _findings(priv)["domains"]["yank.io"]

    # xeno.ai now publishes a template no fallback covers: the shared priors would push {f}{last} out
    monkeypatch.setitem(PAGES, "https://xeno.ai/contact", "<p>Write to lena_park@xeno.ai</p>")
    net = Net()
    _run(prior_world, net, recheck={"xeno.ai"}, update_seed=True, now=T2)

    assert net.connected == ["xeno.l.google.com"]  # yank.io opens nothing
    assert all(a.endswith("@xeno.ai") for a in net.rcpts)
    after = _findings(priv)
    assert (
        after["affiliations"]["aff_raj"] == raj
    )  # tier, best, receipts, candidates, minutes, seconds
    assert after["domains"]["yank.io"] == domains  # and its checked_at, session and DNS status
    assert _lines(seed / "evidence.csv", "aff_lena") == evidence
    assert _lines(priv / "contact_audit.csv", "aff_lena") == audit
    assert _contact(seed, "raj")["checked_at"] == T
    # the rechecked company did move, on the same run
    assert after["affiliations"]["aff_lena"]["candidates"][0]["address"] == "lena_park@xeno.ai"
    assert _contact(seed, "lena")["checked_at"] == T2


def test_recheck_recomputes_a_cached_company_that_suppression_now_touches(prior_world):
    _run(prior_world, update_seed=True)
    (prior_world[1] / "suppress.txt").write_text("rsoni@yank.io\n")
    net = Net()
    _run(prior_world, net, recheck={"xeno.ai"}, update_seed=True, now=T2)
    assert _contact(prior_world[0], "raj")["tier"] == "none"  # not the cached verified row
    assert "rsoni@yank.io" not in (prior_world[1] / "email_findings.json").read_text(
        encoding="utf-8"
    )
    assert net.connected == ["xeno.l.google.com"]


def test_a_cached_alternate_at_a_newly_suppressed_domain_is_dropped_on_offline_runs(alt):
    _run(alt)
    (alt[1] / "suppress.txt").write_text("zetatech.in\n")
    net = Net()
    _run(alt, net, offline=True, update_seed=True)
    data = _findings(alt[1])
    assert data["domains"]["zeta.ai"]["alternates"] == [] and net.connected == []
    assert "zetatech.in" not in json.dumps(data["affiliations"])
    assert "mail_domain" not in {r["kind"] for r in _contact(alt[0], "mina")["receipts"]}


def test_recheck_recomputes_a_cached_company_whose_alternate_domain_is_now_suppressed(alt):
    _run(alt, update_seed=True)
    (alt[1] / "suppress.txt").write_text("zetatech.in\n")
    net = Net()
    _run(alt, net, recheck={"plain.io"}, update_seed=True, now=T2)
    mina = _contact(alt[0], "mina")
    assert "mail_domain" not in {r["kind"] for r in mina["receipts"]} and mina["tier"] != "verified"
    assert "zetatech.in" not in json.dumps(_findings(alt[1])["affiliations"]["aff_mina"])
    assert net.connected == ["plain.l.google.com"]  # recomputed from the cache, still no session
