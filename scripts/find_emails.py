"""Operator-only founder email engine: run the waterfall over the seed catalog.

Reads the seed CSVs, researcher notes and the suppression list. Writes private findings (full
addresses, candidates, SMTP transcripts), rewrites the private audit CSV and, with --update-seed,
the sanitized ``contact_category`` evidence rows plus manifest aggregates. Nothing here sends mail:
the mailbox check only asks RCPT (see ``email_engine.verify``). Public files never get an address.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import io
import json
import re
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from time import perf_counter
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit_contacts import check_domain_dns, compute_waterfall_metrics  # noqa: E402
from scripts.email_engine.names import (  # noqa: E402
    SHARED_ROUTE_LOCALS,
    NameParts,
    classify_local,
    name_parts,
)
from scripts.email_engine.patterns import (  # noqa: E402
    AccuracyReport,
    Candidate,
    candidates,
    domain_formats,
    leave_one_out,
    priors,
)
from scripts.email_engine.sources import (  # noqa: E402
    Found,
    avatar_exists,
    crawl,
    dns_finds,
    http_get,
)
from scripts.email_engine.tiers import Decision, Receipt, decide, public_value  # noqa: E402
from scripts.email_engine.verify import (  # noqa: E402
    MIN_GAP_S,
    DomainCheck,
    _classify,
    _mx_lookup,
    check_domain,
)

FMT = "%Y-%m-%dT%H:%M:%SZ"
METHOD = "engine_v1"
TTL = timedelta(days=30)
TIERS = ("verified", "published", "likely", "guess", "shared", "none", "stale")
MAILBOX = ("accepted", "rejected", "catch_all", "blocked", "not_tested")
MAX_ALTERNATES = 2  # other mail domains tried per company (spec 9)
STAGES = (  # first stage that produced the final tier's evidence
    ("published_site", "Published on the company's website"),
    ("published_dns", "Listed in the company's DNS records"),
    ("researcher_note", "Found by researching public pages"),
    ("format_verified", "Mailbox confirmed by the company's mail server"),
    ("format_likely", "Format inferred from this company's addresses"),
    ("avatar_likely", "Pattern guess backed by a public profile picture"),
    ("prior_guess", "Pattern guess from other companies"),
    ("shared_only", "Only a shared company address"),
    ("none", "Nothing usable"),
)
_STAGE_ORDER = [s for s, _ in STAGES]
BASELINE = {  # the pre-engine manual audit, kept for comparison (spec 5.3)
    "found": 2,
    "attempted": 54,
    "method": "manual check of official pages",
    "date": "2026-12-05",
}
_PUBLISHED_STAGE = {
    "site_page": "published_site",
    "grievance_officer": "published_site",
    "dmarc": "published_dns",
    "soa": "published_dns",
    "researcher_note": "researcher_note",
}
_TIER_STAGE = {
    "verified": "format_verified",
    "likely": "format_likely",
    "guess": "prior_guess",
    "shared": "shared_only",
    "none": "none",
}
_FAILURE = {
    "published_named": "",
    "published_shared": "shared_route_only",
    "unresolved": "no_public_email_on_official_pages",
}
AUDIT_COLUMNS = [
    "affiliation_id", "founder_name", "company_name", "canonical_domain", "city", "source_url",
    "category", "observed_address", "dns_status", "checked_at", "minutes", "cash_inr",
    "failure_reason", "tier", "mailbox", "automated_seconds",
]  # fmt: skip
_AUDIT_SUMMARY_KEYS = (  # what audit_contacts.py publishes as contact_audit_summary
    "is_measured",
    "attempted",
    "published_named",
    "published_shared",
    "unresolved",
    "invalid",
    "dns_valid_among_named",
    "median_minutes_per_attempt",
)
_NAME_RE = re.compile(r"[A-Z][a-z]+(?: [A-Z][a-z.]+){1,2}")  # a clean "First Last"; else prose


@dataclass
class EngineSummary:
    is_measured: bool
    attempted: int
    tiers: dict[str, int]
    found: int  # verified + published: founder-specific, never counts a guess
    waterfall: list[dict[str, Any]]
    mailbox: dict[str, int]
    providers: dict[str, int]  # per domain
    catch_all_domains: int
    blocked_domains: int
    accuracy: dict[str, int]  # prior-only leave-one-out, held-out domain excluded
    accuracy_with_colleagues: dict[str, int]  # only the target address hidden
    calibration: dict[str, str] | None
    median_automated_seconds: float
    manual_minutes_total: float
    smtp_sessions: int
    cash_inr: int = 0
    baseline: dict[str, Any] = field(default_factory=lambda: dict(BASELINE))


@dataclass
class Alternate:
    """A mail domain other than the website's, seen on the company's own pages (private)."""

    domain: str
    source_url: str


def _check_from_json(d: dict[str, Any] | None) -> DomainCheck | None:
    if not d:
        return None
    return DomainCheck(**{**d, "transcript": [tuple(t) for t in d["transcript"]]})


@dataclass
class DomainRun:
    """Everything observed about one domain this run (or restored from the last findings)."""

    checked_at: str
    dns_status: str = "not_checked"
    finds: list[Found] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)
    check: DomainCheck | None = None
    avatar: dict[str, bool | None] = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)
    offsite: list[Found] = field(default_factory=list)  # other-domain addresses on its own pages
    alternates: list[Alternate] = field(default_factory=list)
    alt_checks: dict[str, DomainCheck] = field(default_factory=dict)  # one session per alternate

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> DomainRun:
        return cls(
            d["checked_at"],
            d["dns_status"],
            [Found(**f) for f in d["finds"]],
            d["urls"],
            _check_from_json(d.get("check")),
            d["avatar"],
            d["seconds"],
            [Found(**f) for f in d.get("offsite", [])],  # findings from before alternates: absent
            [Alternate(**a) for a in d.get("alternates", [])],
            {m: c for m, v in d.get("alt_checks", {}).items() if (c := _check_from_json(v))},
        )

    def checks(self) -> list[DomainCheck]:
        return [c for c in (self.check, *self.alt_checks.values()) if c]


@dataclass
class Roster:
    """One domain's addresses, sorted out by owner."""

    published: dict[str, list[Found]]  # affiliation id -> founder-specific addresses
    shared: list[Found]  # outreach routes (hello@, careers@ ...): SHARED_ROUTE_LOCALS only
    finds: list[Found]  # the domain's addresses that can teach its format (no nicknames)
    known: dict[str, NameParts]  # founders by affiliation id, named others as "x:<address>"
    unmapped: list[str] = field(default_factory=list)  # person-shaped, nobody's name: for review


# --- who owns an address ----------------------------------------------------------------------


def _names_match(context: str | None, parts: NameParts) -> bool:
    """Fuzzy: the founder's first and last name both sit among the first few words of the text."""
    words = re.findall(r"[a-z]+", (context or "").lower())[:8]  # a name, not a paragraph
    need = [t for t in (parts.first, parts.last) if t]
    return bool(need) and all(difflib.get_close_matches(t, words, n=1, cutoff=0.8) for t in need)


def _assign(
    domain: str,
    people: dict[str, NameParts],
    finds: list[Found],
    notes: list[tuple[str, Found]],
) -> Roster:
    """Sort finds and researcher notes (affiliation id, find) into founder addresses and routes.

    Only addresses at exactly ``domain`` count: subdomains and vendors are ignored. A note is the
    founder's address when its local part maps to them, or to nobody and is not a role word
    (a nickname the researcher listed for them). A crawled address with an unrelated local part
    is theirs only when the grievance-officer name beside it fuzzily contains their name.
    Role words that are not outreach routes (dmarc@, billing@ ...) are dropped: not a route, not
    format evidence. Person-shaped addresses nobody owns are listed in ``unmapped``. A nickname
    attributed to a founder stays published but is left out of ``finds`` (not a template).
    """
    owned = [(None, f) for f in finds] + notes
    owned = [(aff, f) for aff, f in owned if f.address.endswith("@" + domain)]
    extras: dict[str, NameParts] = {}  # named non-founders: more ground truth for accuracy
    for _, f in owned:
        name = (f.context_name or "").strip() if f.kind == "grievance_officer" else ""
        if _NAME_RE.fullmatch(name) and not any(_names_match(name, p) for p in people.values()):
            extras[f"x:{f.address}"] = name_parts(name)
    known = {**people, **extras}
    published: dict[str, list[Found]] = {aff: [] for aff in people}
    shared: list[Found] = []
    unmapped: set[str] = set()
    nicknames: set[int] = set()  # founder addresses no template makes: published, never evidence
    for i, (owner, f) in enumerate(owned):
        local = f.address.rpartition("@")[0]
        kind, key, _ = classify_local(local, known)
        if kind == "role":
            if local in SHARED_ROUTE_LOCALS:
                shared.append(f)
        elif key in people:
            published[key].append(f)
        elif key is None and owner and f.kind == "researcher_note":
            published[owner].append(f)
            nicknames.add(i)
        elif key is None and (
            match := next((a for a, p in people.items() if _names_match(f.context_name, p)), None)
        ):
            published[match].append(f)
            nicknames.add(i)
        elif kind == "person_shape":
            unmapped.add(f.address)
    evidence = [f for i, (_, f) in enumerate(owned) if i not in nicknames]
    return Roster(published, shared, evidence, known, sorted(unmapped))


def _suppress(roster: Roster, mail_domains: set[str], addrs: set[str]) -> tuple[set[str], set[str]]:
    """Drop suppressed addresses; a founder with one suppressed is out entirely.

    ``mail_domains``: the website domain and the company's alternates, where a name maps to a
    founder. Returns (suppressed affiliation ids, every address removed).
    """
    people = {aff: roster.known[aff] for aff in roster.published}
    out = {aff for aff, fs in roster.published.items() if any(f.address in addrs for f in fs)}
    for a in addrs:
        kind, key, _ = classify_local(a.rpartition("@")[0], people)
        if a.rpartition("@")[2] in mail_domains and kind == "person_known":
            out.add(key)
    gone = addrs | {f.address for aff in out for f in roster.published[aff]}
    for aff in roster.published:
        roster.published[aff] = (
            [] if aff in out else [f for f in roster.published[aff] if f.address not in gone]
        )
    roster.shared = [f for f in roster.shared if f.address not in gone]
    roster.finds = [f for f in roster.finds if f.address not in gone]
    roster.unmapped = [a for a in roster.unmapped if a not in gone]
    return out, gone


def _scrub(run: DomainRun, gone: set[str]) -> None:
    """Suppressed addresses leave the stored observations too (cached finds, SMTP receipts).

    An alternate domain only stands while an address at it survives, and so does its session.
    """
    run.finds = [f for f in run.finds if f.address not in gone]
    run.offsite = [f for f in run.offsite if f.address not in gone]
    run.alternates = [
        a for a in run.alternates if any(f.address.endswith("@" + a.domain) for f in run.offsite)
    ]
    run.alt_checks = {
        a.domain: run.alt_checks[a.domain] for a in run.alternates if a.domain in run.alt_checks
    }
    run.avatar = {a: v for a, v in run.avatar.items() if a not in gone}
    for check in run.checks():
        check.results = {a: r for a, r in check.results.items() if a not in gone}
        check.transcript = [
            t for t in check.transcript if not any(a in " ".join(map(str, t)).lower() for a in gone)
        ]


def _shares_name(host: str, domain: str) -> bool:
    """navana.ai -> navanatech.in shares the company's name; a law firm or data-protection
    representative named on its privacy page does not, and is never asked about founders."""
    a, b = (h.split(".")[0].replace("-", "") for h in (host, domain))
    return len(min(a, b, key=len)) >= 3 and (a in b or b in a)


def _alternates(
    offsite: list[Found], mx_lookup: Callable[[str], list[str]], skip: set[str], domain: str
) -> list[Alternate]:
    """The first MAX_ALTERNATES domains (page order) of off-site addresses that carry the
    company's name and have MX records.

    ``skip``: suppressed domains, catalog companies (their own session) and ones another company
    already claimed this run. Each domain is looked up at most once.
    """
    out: list[Alternate] = []
    tried = set(skip)
    for f in offsite:
        host = f.address.rpartition("@")[2]
        if host not in tried and _shares_name(host, domain):
            tried.add(host)
            if mx_lookup(host):
                out.append(Alternate(host, f.source_url))
        if len(out) == MAX_ALTERNATES:
            break
    return out


def _record_addresses(rec: dict[str, Any]) -> set[str]:
    """Every address a cached affiliation record names."""
    named = (rec["best_address"], *rec["published"], *rec["shared"])
    return {a for a in (*named, *(c["address"] for c in rec["candidates"])) if a}


# --- planning ---------------------------------------------------------------------------------


def _ordered(roster: Roster, cands: dict[str, list[Candidate]]) -> list[str]:
    """RCPT order: published founder addresses, each founder's top candidate, shared routes
    (they feed the calibration and drop dead routes), then the next candidates round-robin.
    shortcut: one session cannot stop per founder once one is accepted (spec 5.1), so the 10-RCPT
    cap is simply spent in this fixed order."""
    plan = [f.address for fs in roster.published.values() for f in fs]
    plan += [cs[0].address for cs in cands.values() if cs]
    plan += [f.address for f in roster.shared]
    depth = max(map(len, cands.values()), default=0)
    plan += [cs[i].address for i in range(1, depth) for cs in cands.values() if i < len(cs)]
    return list(dict.fromkeys(plan))


def _stage(decision: Decision, published: list[Found]) -> str:
    stages = [_PUBLISHED_STAGE[f.kind] for f in published if f.address == decision.best_address]
    if stages:
        return min(stages, key=_STAGE_ORDER.index)
    if decision.tier == "likely" and any(r.kind == "format_prior" for r in decision.receipts):
        return "avatar_likely"  # a prior alone is no evidence: only the profile picture lifted it
    return _TIER_STAGE[decision.tier]


def _with_colleagues(
    truth: list[tuple[str, NameParts, str]],
    formats: dict[str, Counter[str]],
    rosters: dict[str, Roster],
    rejected: set[str],
) -> AccuracyReport:
    """Like leave_one_out, but only the target address is hidden: its colleagues (the ones the
    server did not reject) still teach the format."""
    top1 = top3 = 0
    misses: list[str] = []
    for domain, parts, address in truth:
        roster = rosters[domain]
        others = [f for f in roster.finds if f.address != address and f.address not in rejected]
        counts = domain_formats(others, roster.known)
        ranked = [
            c.address for c in candidates(parts, domain, counts, priors(formats, exclude=domain))
        ]
        top1 += ranked[:1] == [address]
        top3 += address in ranked[:3]
        if ranked[:1] != [address]:
            misses.append(address)
    return AccuracyReport(len(truth), top1, top3, misses)


class _Clock:
    """Stage timing that leaves out time spent in throttle sleeps (crawl 1 req/s, session gap)."""

    def __init__(self, sleep: Callable[[float], None]) -> None:
        self._sleep, self.slept = sleep, 0.0

    def sleep(self, seconds: float) -> None:
        self.slept += seconds
        self._sleep(seconds)

    @contextmanager
    def stage(self, seconds: dict[str, float], name: str) -> Iterator[None]:
        start, slept = perf_counter(), self.slept
        try:
            yield
        finally:
            spent = max(0.0, perf_counter() - start - (self.slept - slept))
            seconds[name] = seconds.get(name, 0.0) + spent  # one company, several mail domains


def _calibration(
    domains: list[str], runs: dict[str, DomainRun], rosters: dict[str, Roster]
) -> dict[str, str] | None:
    """The verifier's controlled checks, read off the sessions already run (no extra session).

    positive: a shared route a server accepted, on a domain that is not catch-all. negative: that
    domain's random-address probe, which the server rejected. ambiguous: the first catch-all
    domain, whose random-address probe was accepted. None when either domain is missing.
    """
    with_route = next(
        (
            c
            for d in domains
            if (c := runs[d].check)
            and c.catch_all is False
            and any(c.results.get(f.address) == "accepted" for f in rosters[d].shared)
        ),
        None,
    )
    catch_all = next((d for d in domains if (c := runs[d].check) and c.catch_all), None)
    probe = (
        next((t for t in with_route.transcript if str(t[0]).startswith("rcpt ")), None)
        if with_route
        else None
    )
    if not probe or not catch_all:
        return None
    return {
        "positive": "accepted",
        "negative": _classify(probe[1], probe[2]),
        "ambiguous": "catch_all",
    }


def _assert_no_address(*public: Any) -> None:
    """Last guard before a public file is written: no ``@`` anywhere in the aggregates."""
    if "@" in json.dumps(public):
        raise ValueError("public aggregates must not contain an address")  # never echo the value


# --- files ------------------------------------------------------------------------------------


def _rows(path: Path, optional: bool = False) -> list[dict[str, str]]:
    if optional and not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")  # no newline translation: LF stays LF
    tmp.replace(path)


def _evidence_text(path: Path, updates: dict[str, tuple[dict[str, Any], str]]) -> str:
    """The evidence CSV with only the given contact rows' value and dates replaced."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    col = {name: i for i, name in enumerate(rows[0])}
    done: set[str] = set()
    for row in rows[1:]:
        if not row or row[col["predicate"]] != "contact_category":
            continue
        aff = row[col["subject_id"]]
        if row[col["subject_type"]] == "affiliation" and aff in updates:
            value, checked_at = updates[aff]
            row[col["value_json"]] = json.dumps(value)
            row[col["observed_at"]] = checked_at
            row[col["expires_at"]] = (datetime.strptime(checked_at, FMT) + TTL).strftime(FMT)
            done.add(aff)
    if missing := sorted(set(updates) - done):
        raise ValueError(f"evidence.csv has no contact_category row for: {', '.join(missing)}")
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


# --- the engine -------------------------------------------------------------------------------


def run_engine(
    seed_dir: Path,
    private_dir: Path,
    *,
    fetch: Callable[[str], tuple[int, str, str]] | None = None,
    resolve: Callable[[str, str], list[str]] | None = None,
    smtp_factory: Callable[[str], Any] | None = None,
    mx_lookup: Callable[[str], list[str]] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    now: str | None = None,
    offline: bool = False,
    recheck: set[str] | None = None,
    smtp: bool = True,
    update_seed: bool = False,
    dns_check: Callable[[str, dict[str, str]], str] = check_domain_dns,
) -> EngineSummary:
    now = now or datetime.now(UTC).strftime(FMT)
    clock = _Clock(sleep)
    fetch = fetch or partial(http_get, sleep=clock.sleep)
    warnings: list[str] = []

    # -- inputs
    founders = {r["id"]: r["display_name"] for r in _rows(seed_dir / "founders.csv")}
    companies = {r["id"]: r for r in _rows(seed_dir / "companies.csv")}
    affs = sorted(_rows(seed_dir / "affiliations.csv"), key=lambda r: r["id"])
    contact_rows = {
        r["subject_id"]: r
        for r in _rows(seed_dir / "evidence.csv")
        if r["subject_type"] == "affiliation" and r["predicate"] == "contact_category"
    }
    old_audit = {r["affiliation_id"]: r for r in _rows(private_dir / "contact_audit.csv", True)}
    meta: dict[str, dict[str, str]] = {}
    people: dict[str, dict[str, NameParts]] = {}
    for r in affs:
        company = companies[r["company_id"]]
        domain = company["canonical_domain"].strip().lower()
        meta[r["id"]] = {
            "founder": founders[r["founder_id"]],
            "company": company["name"],
            "city": company["city"],
            "domain": domain,
        }
        people.setdefault(domain, {})[r["id"]] = name_parts(founders[r["founder_id"]])
    domains = sorted(people)
    for d in sorted((recheck or set()) - set(domains)):
        warnings.append(f"--recheck: {d!r} is not a catalog company domain, ignored")
        print("warning:", warnings[-1], file=sys.stderr)

    notes: dict[str, list[tuple[str, Found]]] = {}
    minutes: dict[str, float] = {}
    ignored: list[str] = []
    for line_no, r in enumerate(_rows(private_dir / "contact_notes.csv", True), start=2):
        aff, address = r["affiliation_id"].strip(), r["address"].strip().lower()
        if aff not in meta:
            warnings.append(
                f"contact_notes.csv line {line_no}: unknown affiliation id {aff!r}, ignored"
            )
            print("warning:", warnings[-1], file=sys.stderr)
            continue
        minutes[aff] = minutes.get(aff, 0.0) + float(r.get("minutes") or 0)
        domain = meta[aff]["domain"]
        source_url = (r.get("source_url") or "").strip()
        own = address.endswith("@" + domain) and address.count("@") == 1
        if own and not source_url:
            warnings.append(f"contact_notes.csv line {line_no}: no source_url for {aff!r}, ignored")
            print("warning:", warnings[-1], file=sys.stderr)  # a find needs a receipt
        elif own:
            found = Found(address, "researcher_note", source_url, None)
            notes.setdefault(domain, []).append((aff, found))
        elif address:
            ignored.append(address)  # shortcut: only the company's own domain is checked or tiered

    suppress_file = private_dir / "suppress.txt"
    lines = suppress_file.read_text(encoding="utf-8").splitlines() if suppress_file.exists() else []
    entries = {s for line in lines if (s := line.strip().lower()) and not s.startswith("#")}
    sup_domains = {e for e in entries if "@" not in e}
    sup_addrs = entries - sup_domains

    cached: dict[str, Any] = {}
    if offline or recheck is not None:
        try:
            cached = json.loads((private_dir / "email_findings.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cached = {}

    def live(d: str) -> bool:  # network only for these: --recheck leaves every other company cached
        return not offline and (recheck is None or d in recheck) and d not in sup_domains

    mx = mx_lookup or _mx_lookup
    # alternates another company already holds (cached, not rechecked) may not get a second session
    taken = {
        a["domain"]
        for d in domains
        if not live(d)
        for a in cached.get("domains", {}).get(d, {}).get("alternates", [])
    }
    # -- pass 1: discovery (a suppressed domain is never touched, not even by DNS)
    dns_cache: dict[str, str] = {}
    seed_dns = {
        meta[aff]["domain"]: json.loads(row["value_json"]).get("dns_status", "not_checked")
        for aff, row in contact_rows.items()
        if aff in meta
    }
    runs: dict[str, DomainRun] = {}
    for d in domains:
        if d in sup_domains:
            runs[d] = DomainRun(now)
        elif not live(d) and d in cached.get("domains", {}):
            runs[d] = DomainRun.from_json(cached["domains"][d])
        elif not live(d):
            runs[d] = DomainRun(now, seed_dns.get(d, "not_checked"))
        else:
            run = runs[d] = DomainRun(now)
            with clock.stage(run.seconds, "crawl"):
                run.finds, run.urls, run.offsite = crawl(d, fetch)
            with clock.stage(run.seconds, "dns"):
                run.finds += dns_finds(d, resolve)
                run.dns_status = dns_check(d, dns_cache)
                run.offsite = [f for f in run.offsite if f.address not in sup_addrs]
                run.alternates = _alternates(run.offsite, mx, taken | set(domains) | sup_domains, d)
                taken |= {a.domain for a in run.alternates}

    rosters: dict[str, Roster] = {}
    suppressed: set[str] = set()
    for d in domains:
        if d in sup_domains:  # no finds, no notes: nothing about this domain is read
            rosters[d] = _assign(d, people[d], [], [])
            suppressed |= set(people[d])
            continue
        rosters[d] = _assign(d, people[d], runs[d].finds, notes.get(d, []))
        out, gone = _suppress(rosters[d], {d, *(a.domain for a in runs[d].alternates)}, sup_addrs)
        owners = {aff: rosters[d].known[aff] for aff in out}  # their alternate-domain addresses too
        gone |= {
            f.address
            for f in runs[d].offsite
            if f.address.rpartition("@")[2] in sup_domains
            or classify_local(f.address.rpartition("@")[0], owners)[0] == "person_known"
        }
        suppressed |= out
        _scrub(runs[d], gone)

    formats = {d: domain_formats(rosters[d].finds, rosters[d].known) for d in domains}

    # -- pass 2: candidates, one mailbox session per domain, avatar corroboration, tiers
    decisions: dict[str, Decision] = {}
    cands_by_aff: dict[str, list[Candidate]] = {}
    kept: dict[str, dict[str, Any]] = {}  # --recheck: affiliation id -> its cached row, as it was
    gap = False  # a session was already asked for: keep MIN_GAP_S between domains
    for d in domains:
        run, roster = runs[d], rosters[d]
        recs = [cached.get("affiliations", {}).get(aff) for aff in people[d]]
        touched = any(  # suppression since the last run: recompute (and drop) rather than reuse
            a in sup_addrs or a.rpartition("@")[2] in sup_domains
            for rec in recs
            if rec
            for a in _record_addresses(rec)
        )
        if (
            recheck is not None
            and not offline
            and d not in recheck
            and d not in sup_domains
            and all(recs)
            and not touched
            and not set(people[d]) & suppressed
        ):  # a company outside the list keeps every cached row: fresh priors must not move it
            for aff, rec in zip(people[d], recs, strict=True):
                kept[aff] = rec
                cands_by_aff[aff] = [Candidate(**c) for c in rec["candidates"]]
                receipts = [
                    Receipt(x["kind"], x["label"], x["observedAt"]) for x in rec["receipts"]
                ]
                decisions[aff] = Decision(
                    rec["tier"], rec["best_address"], rec["category"], rec["mailbox"], receipts
                )
            continue
        prior = priors(formats, exclude=d)
        mail = {d: formats[d]}  # mail domain -> learned formats; the website domain goes first
        for a in run.alternates:
            seen = [f for f in run.offsite if f.address.endswith("@" + a.domain)]
            mail[a.domain] = domain_formats(seen, roster.known)
        cands_at = {
            m: {
                aff: [c for c in candidates(p, m, counts, prior) if c.address not in sup_addrs]
                for aff, p in people[d].items()
                if aff not in suppressed
            }
            for m, counts in mail.items()
        }
        for m in mail if live(d) else ():
            routes = roster if m == d else Roster({}, [], [], {})  # published routes: website only
            ordered = _ordered(routes, cands_at[m])
            ask = smtp and bool(ordered)
            with clock.stage(run.seconds, "smtp"):
                if ask and gap:
                    clock.sleep(MIN_GAP_S)  # between sessions; stage seconds leave it out
                gap = gap or ask
                check = check_domain(m, ordered, smtp_factory, mx_lookup, max_rcpt=10 if ask else 0)
            if m == d:
                run.check = check
            else:
                run.alt_checks[m] = check
            with clock.stage(run.seconds, "avatar"):
                # corroboration only, and only for the best guess where no mailbox can be confirmed
                for aff, cs in cands_at[m].items():
                    top = cs[0].address if cs else ""
                    if (
                        top
                        and not roster.published[aff]
                        and check.results.get(top) in ("catch_all", "blocked")
                    ):
                        run.avatar[top] = avatar_exists(top, fetch)
        answers = {m: c for m, c in ((d, run.check), *run.alt_checks.items()) if c}
        for aff in people[d]:
            cands_by_aff[aff] = [c for m in mail for c in cands_at[m].get(aff, [])]
            decisions[aff] = (
                Decision("none", None, "unresolved", "not_tested", [])
                if aff in suppressed
                else decide(
                    roster.published[aff],
                    roster.shared,
                    cands_by_aff[aff],
                    {a: r for c in answers.values() for a, r in c.results.items()},
                    {m: c.catch_all for m, c in answers.items()},
                    run.checked_at,
                    run.avatar,
                    mail_domain=bool(run.alternates),
                )
            )

    # -- controlled checks of the verifier, read off the sessions above (never an extra session)
    calibration = _calibration(domains, runs, rosters)

    # -- accuracy: every founder address and every named person's address a server did not reject.
    # A founder address no template can make (a nickname) is in the truth and misses by design.
    rejected = {
        a for d in domains if (c := runs[d].check) for a, r in c.results.items() if r == "rejected"
    }
    clean = {
        d: domain_formats(
            [f for f in rosters[d].finds if f.address not in rejected], rosters[d].known
        )
        for d in domains
    }
    truth: list[tuple[str, NameParts, str]] = []
    founder_truth: list[tuple[str, NameParts, str]] = []
    for d in domains:
        roster = rosters[d]
        named = {f.address: people[d][aff] for aff, fs in roster.published.items() for f in fs}
        mine = [(d, p, a) for a, p in sorted(named.items()) if a not in rejected]
        others = []
        for a in sorted({f.address for f in roster.finds} - named.keys() - rejected):
            kind, key, _ = classify_local(a.rpartition("@")[0], roster.known)
            if kind == "person_known":  # not a founder: a named person, e.g. the grievance officer
                others.append((d, roster.known[key], a))
        founder_truth += mine
        truth += mine + others
    solo = leave_one_out(truth, clean)
    solo_founders = leave_one_out(founder_truth, clean)
    colleagues = _with_colleagues(truth, clean, rosters, rejected)
    colleagues_founders = _with_colleagues(founder_truth, clean, rosters, rejected)

    # -- per-affiliation results
    audit_rows: list[dict[str, Any]] = []
    values: dict[str, tuple[dict[str, Any], str]] = {}
    records: dict[str, dict[str, Any]] = {}
    for r in affs:
        aff, m = r["id"], meta[r["id"]]
        run, roster, decision = runs[m["domain"]], rosters[m["domain"]], decisions[r["id"]]
        mailbox = run.check.results if run.check else {}
        values[aff] = (
            public_value(decision, run.dns_status, run.checked_at, METHOD),
            run.checked_at,
        )
        old = old_audit.get(aff, {})
        observed = ""
        if rec := kept.get(aff):
            seconds, manual = rec["automated_seconds"], rec["minutes"]
            routes = {
                "published_named": rec["published"],
                "published_shared": [a for a in rec["shared"] if mailbox.get(a) != "rejected"],
            }
            observed = next(iter(routes.get(decision.category, [])), "")
        else:
            seconds = round(sum(run.seconds.values()) / len(people[m["domain"]]), 2)
            manual = round(minutes[aff], 2) if aff in minutes else float(old.get("minutes") or 1.2)
            if decision.category == "published_named":
                observed = roster.published[aff][0].address
            elif decision.category == "published_shared":
                observed = next(
                    f.address for f in roster.shared if mailbox.get(f.address) != "rejected"
                )
        audit_rows.append(
            {
                "affiliation_id": aff,
                "founder_name": m["founder"],
                "company_name": m["company"],
                "canonical_domain": m["domain"],
                "city": m["city"],
                "source_url": contact_rows[aff]["source_url"]
                if aff in contact_rows
                else old.get("source_url", ""),
                "category": decision.category,
                "observed_address": observed,
                "dns_status": run.dns_status,
                "checked_at": run.checked_at,
                "minutes": manual,
                "cash_inr": 0,
                "failure_reason": _FAILURE[decision.category],
                "tier": decision.tier,
                "mailbox": decision.mailbox_status,
                "automated_seconds": seconds,
            }
        )
        records[aff] = rec or {
            "founder": m["founder"],
            "domain": m["domain"],
            "tier": decision.tier,
            "best_address": decision.best_address,
            "category": decision.category,
            "mailbox": decision.mailbox_status,
            "stage": _stage(decision, roster.published[aff]),
            "published": [f.address for f in roster.published[aff]],
            "shared": list(dict.fromkeys(f.address for f in roster.shared)),  # one entry per route
            "candidates": [asdict(c) for c in cands_by_aff[aff]],
            "receipts": [
                {"kind": x.kind, "label": x.label, "observedAt": x.observed_at}
                for x in decision.receipts
            ],
            "automated_seconds": seconds,
            "minutes": manual,
        }

    # -- aggregates
    metrics = compute_waterfall_metrics(audit_rows)
    checks = [c for d in domains for c in runs[d].checks()]
    stage_counts = Counter(rec["stage"] for rec in records.values())
    tiers = {t: metrics.get("tiers", {}).get(t, 0) for t in TIERS}
    opened = sum(1 for c in checks if c.transcript and c.transcript[0][0] != "connect")
    seconds_all = [row["automated_seconds"] for row in audit_rows]
    summary = EngineSummary(
        is_measured=metrics["is_measured"],
        attempted=metrics["attempted"],
        tiers=tiers,
        found=tiers["verified"] + tiers["published"],
        waterfall=[
            {"stage": s, "label": label, "resolved": stage_counts[s]} for s, label in STAGES
        ],
        mailbox={s: metrics.get("mailbox", {}).get(s, 0) for s in MAILBOX},
        providers=dict(sorted(Counter(c.provider for c in checks).items())),
        catch_all_domains=sum(1 for c in checks if c.catch_all),
        blocked_domains=sum(
            1 for c in checks if c.catch_all is None and "blocked" in c.results.values()
        ),
        accuracy=_accuracy(solo, solo_founders),
        accuracy_with_colleagues=_accuracy(colleagues, colleagues_founders),
        calibration=calibration,
        median_automated_seconds=round(statistics.median(seconds_all), 2) if seconds_all else 0.0,
        manual_minutes_total=round(sum(minutes.values()), 2),
        smtp_sessions=opened,  # one per domain: a refused connection is not a session
    )

    # -- outputs: private first, public last, and only after every public value passed the sanitizer
    private_dir.mkdir(parents=True, exist_ok=True)
    findings = {
        "observed_at": now,
        "offline": offline,
        "domains": {d: {**asdict(runs[d]), "suppressed": d in sup_domains} for d in domains},
        "affiliations": records,
        "calibration": calibration,
        "accuracy_misses": {"prior_only": solo.misses, "with_colleagues": colleagues.misses},
        "ignored_notes": sorted(ignored),
        "unmapped_person_shapes": sorted({a for r in rosters.values() for a in r.unmapped}),
        "warnings": warnings,
        "summary": asdict(summary),
    }
    _write(
        private_dir / "email_findings.json", json.dumps(findings, sort_keys=True, indent=2) + "\n"
    )
    audit = io.StringIO(newline="")
    writer = csv.DictWriter(audit, fieldnames=AUDIT_COLUMNS)
    writer.writeheader()
    writer.writerows(audit_rows)
    _write(private_dir / "contact_audit.csv", audit.getvalue())
    if update_seed:
        evidence = _evidence_text(seed_dir / "evidence.csv", values)
        manifest_path = seed_dir / "catalog_manifest.json"
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        )
        manifest["contact_audit_summary"] = {k: metrics[k] for k in _AUDIT_SUMMARY_KEYS}
        manifest["email_engine_summary"] = asdict(summary)
        _assert_no_address(manifest["contact_audit_summary"], manifest["email_engine_summary"])
        _write(seed_dir / "evidence.csv", evidence)
        _write(manifest_path, json.dumps(manifest, indent=2) + "\n")
    return summary


def _accuracy(everyone: AccuracyReport, founders: AccuracyReport) -> dict[str, int]:
    return {
        "n": everyone.n,
        "top1": everyone.top1,
        "top3": everyone.top3,
        "founder_n": founders.n,
        "founder_top1": founders.top1,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the founder email waterfall (operator only).")
    parser.add_argument(
        "--offline", action="store_true", help="no network: reuse the last findings"
    )
    parser.add_argument(
        "--recheck",
        metavar="DOMAIN[,DOMAIN...]",
        help="network only for these company domains; every other company reuses the last "
        "findings, as with --offline (ignored together with --offline)",
    )
    parser.add_argument(
        "--no-smtp", action="store_true", help="crawl and DNS only, no mailbox checks"
    )
    parser.add_argument(
        "--update-seed", action="store_true", help="rewrite the sanitized public rows"
    )
    parser.add_argument("--seed-dir", type=Path, default=ROOT / "data" / "seed")
    parser.add_argument("--private-dir", type=Path, default=ROOT / "data" / "private")
    args = parser.parse_args(argv)
    recheck = None
    if args.recheck is not None:
        recheck = {d.strip().lower() for d in args.recheck.split(",") if d.strip()}
        if not recheck:
            parser.error("--recheck needs at least one domain")
    summary = run_engine(
        args.seed_dir,
        args.private_dir,
        offline=args.offline,
        recheck=recheck,
        smtp=not args.no_smtp,
        update_seed=args.update_seed,
    )
    print(json.dumps(asdict(summary), indent=2))  # aggregates only: no address in here
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
