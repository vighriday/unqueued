"""Public-source extraction: pages, grievance officers, DNS, avatar (fictional data, no network)."""

from __future__ import annotations

import hashlib
import urllib.error
import urllib.request
from email.message import Message

import pytest
from scripts.email_engine import sources
from scripts.email_engine.sources import (
    CRAWL_PATHS,
    MAIL_EXCLUDED,
    Found,
    avatar_exists,
    crawl,
    decode_cfemail,
    dns_finds,
    extract_from_html,
    extract_offsite,
    http_get,
    parse_dmarc,
    parse_soa_rname,
)


def _cf(address: str, key: int = 0x42) -> str:
    """Cloudflare email-protection encoding: key byte then each char XOR key, as hex."""
    return f"{key:02x}" + "".join(f"{ord(c) ^ key:02x}" for c in address)


def _addresses(finds: list[Found]) -> list[str]:
    return [f.address for f in finds]


# --- extraction -------------------------------------------------------------------------------


def test_cfemail():
    assert decode_cfemail("422302206c212d") == "a@b.co"
    assert decode_cfemail(_cf("hi@acme.in", key=0x07)) == "hi@acme.in"


def test_cfemail_invalid_hex_raises_value_error():
    with pytest.raises(ValueError):
        decode_cfemail("zz")


def test_html_mailto_and_domain_filter():
    finds = extract_from_html(
        '<a href="mailto:x@acme.in">x</a> y@gmail.com', "https://acme.in/", "acme.in"
    )
    assert _addresses(finds) == ["x@acme.in"]
    assert (finds[0].kind, finds[0].source_url, finds[0].context_name) == (
        "site_page",
        "https://acme.in/",
        None,
    )


def test_html_keeps_subdomains_drops_lookalikes_and_assets():
    html = "a@mail.acme.in b@notacme.in c@acme.in.evil.example logo@2x.png d@ACME.IN"
    assert _addresses(extract_from_html(html, "https://acme.in/", "acme.in")) == [
        "a@mail.acme.in",
        "d@acme.in",
    ]


def test_offsite_addresses_are_a_separate_list_and_company_finds_are_unchanged():
    html = (
        '<a href="mailto:hi@acme.in">hi</a> <a href="mailto:team@acmetech.in">t</a> '
        "ops@mail.acme.in lookalike@notacme.in team@acmetech.in"
    )
    url = "https://acme.in/contact"
    assert _addresses(extract_from_html(html, url, "acme.in")) == ["hi@acme.in", "ops@mail.acme.in"]
    off = extract_offsite(html, url, "acme.in")
    assert _addresses(off) == ["team@acmetech.in", "lookalike@notacme.in"]  # deduped, in page order
    assert (off[0].kind, off[0].source_url, off[0].context_name) == ("site_page", url, None)


def test_offsite_free_mail_and_vendor_domains_are_excluded_with_subdomains():
    html = (
        "a@gmail.com b@Outlook.com c@o4.ingest.sentry.io d@zoho.com e@mail.dmarcian.com "
        "f@xtech.in g@zohomail.in"  # zohomail.in is not zoho.com: nothing special-cases it
    )
    assert _addresses(extract_offsite(html, "https://acme.in/", "acme.in")) == [
        "f@xtech.in",
        "g@zohomail.in",
    ]
    assert {
        "gmail.com",
        "googlemail.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
    } <= MAIL_EXCLUDED
    assert {"yahoo.com", "icloud.com", "proton.me", "zoho.com", "rediffmail.com"} <= MAIL_EXCLUDED


@pytest.mark.parametrize(
    "domain",
    [
        "yahoo.in",
        "ymail.com",
        "aol.com",
        "msn.com",
        "outlook.in",
        "live.in",
        "zendesk.com",
        "freshdesk.com",
        "freshservice.com",
        "hubspot.com",
        "hs-inbox.com",
        "intercom.io",
        "intercom-mail.com",
        "helpscoutapp.com",
        "zohodesk.com",
        "zohodesk.in",
        "sendgrid.net",
        "mailgun.org",
        "amazonses.com",
        "mailchimp.com",
        "mcsv.net",
    ],
)
def test_offsite_more_free_mail_and_vendor_domains_are_excluded_with_subdomains(domain):
    assert domain in MAIL_EXCLUDED
    html = f"a@{domain} b@mail.{domain} keep@xtech.in"
    assert _addresses(extract_offsite(html, "https://acme.in/", "acme.in")) == ["keep@xtech.in"]
    assert extract_from_html(html, "https://acme.in/", "acme.in") == []  # never a company find


def test_offsite_asset_names_are_not_addresses():
    html = (
        "logo@2x.png hero@3x.JPG a@b.jpeg c@d.gif e@f.svg g@h.webp i@j.css k@l.js "
        "sprite.png@cdn.xtech.in icon.svg@xtech.in real@xtech.in"
    )
    assert _addresses(extract_offsite(html, "https://acme.in/", "acme.in")) == ["real@xtech.in"]
    # a company-domain address is judged as before: only the off-site list is filtered
    assert _addresses(extract_from_html("hi@acme.in", "https://acme.in/", "acme.in")) == [
        "hi@acme.in"
    ]


def test_offsite_grievance_officer_keeps_its_kind_and_name():
    html = "<p>Grievance Officer: Mina Das, email: mina.das@xtech.in</p>"
    off = extract_offsite(html, "https://acme.in/privacy", "acme.in")
    assert [(f.address, f.kind, f.context_name) for f in off] == [
        ("mina.das@xtech.in", "grievance_officer", "Mina Das")
    ]


def test_html_cfemail_decoded():
    html = (
        f'<a href="/cdn-cgi/l/email-protection#{_cf("hi@acme.in")}" class="__cf_email__" '
        f'data-cfemail="{_cf("hi@acme.in")}">[email&#160;protected]</a>'
        '<span data-cfemail="nothex">[email protected]</span>'
    )
    assert _addresses(extract_from_html(html, "https://acme.in/contact", "acme.in")) == [
        "hi@acme.in"
    ]


def test_html_dedupes_and_lowercases_and_decodes_entities():
    html = 'Hi@Acme.in <a href="mailto:hi@acme.in?subject=x">hi@acme.in</a> ravi&#64;acme.in.'
    assert _addresses(extract_from_html(html, "https://acme.in/", "acme.in")) == [
        "hi@acme.in",
        "ravi@acme.in",
    ]


def test_grievance_officer():
    finds = extract_from_html(
        "<p>Grievance Officer: Ravi Shah, ravi@acme.in</p>", "https://acme.in/privacy", "acme.in"
    )
    assert finds[0].kind == "grievance_officer" and finds[0].context_name == "Ravi Shah"
    assert (finds[0].address, finds[0].source_url) == ("ravi@acme.in", "https://acme.in/privacy")


def test_grievance_officer_labelled_block():
    html = (
        "<h3>Grievance Redressal Officer</h3><p>Name: Ravi Shah</p>"
        '<p>Email: <a href="mailto:ravi@acme.in">ravi@acme.in</a></p>'
    )
    finds = extract_from_html(html, "https://acme.in/terms", "acme.in")
    assert [(f.address, f.kind, f.context_name) for f in finds] == [
        ("ravi@acme.in", "grievance_officer", "Ravi Shah")
    ]


def test_grievance_only_marks_first_address_after_marker():
    html = "Grievance Officer: Ravi Shah, ravi@acme.in. General enquiries: hello@acme.in"
    finds = extract_from_html(html, "https://acme.in/privacy", "acme.in")
    assert [(f.address, f.kind) for f in finds] == [
        ("ravi@acme.in", "grievance_officer"),
        ("hello@acme.in", "site_page"),
    ]


def test_grievance_marker_beyond_200_chars_is_plain_site_page():
    html = "Grievance Officer: Ravi Shah. " + "x" * 220 + " ravi@acme.in"
    finds = extract_from_html(html, "https://acme.in/privacy", "acme.in")
    assert [(f.kind, f.context_name) for f in finds] == [("site_page", None)]


def test_grievance_without_a_name_has_no_context():
    finds = extract_from_html("Grievance Officer: ravi@acme.in", "https://acme.in/p", "acme.in")
    assert [(f.kind, f.context_name) for f in finds] == [("grievance_officer", None)]


# --- DNS --------------------------------------------------------------------------------------


def test_parse_dmarc():
    txt = "v=DMARC1; p=none; rua=mailto:dev@acme.in,mailto:x@dmarc-reports.example.net"
    assert _addresses(parse_dmarc(txt, "acme.in")) == ["dev@acme.in"]


def test_parse_dmarc_ruf_size_suffix_case_and_dedupe():
    txt = (
        "v=DMARC1; p=reject; rua=mailto:Dev@Acme.in!10m; ruf=mailto:dev@acme.in, mailto:qa@acme.in"
    )
    found = parse_dmarc(txt, "acme.in")
    assert _addresses(found) == ["dev@acme.in", "qa@acme.in"]
    assert found[0].kind == "dmarc" and found[0].context_name is None
    assert parse_dmarc("v=spf1 -all", "acme.in") == []


def test_soa():
    assert parse_soa_rname("admin.acme.in.", "acme.in").address == "admin@acme.in"
    assert parse_soa_rname("dns.cloudflare.example.", "acme.in") is None


def test_soa_escaped_dot_and_kind():
    found = parse_soa_rname(r"first\.last.acme.in.", "acme.in")
    assert (found.address, found.kind) == ("first.last@acme.in", "soa")
    assert parse_soa_rname("nodots", "acme.in") is None


def test_dns_finds_uses_injected_resolver():
    answers = {
        ("_dmarc.acme.in", "TXT"): ["v=DMARC1; p=none; rua=mailto:dev@acme.in"],
        ("acme.in", "SOA"): ["ns1.acme.in. admin.acme.in. 2024010101 7200 3600 1209600 3600"],
    }
    seen: list[tuple[str, str]] = []

    def resolve(name: str, rtype: str) -> list[str]:
        seen.append((name, rtype))
        return answers.get((name, rtype), [])

    finds = dns_finds("acme.in", resolve=resolve)
    assert [(f.address, f.kind) for f in finds] == [
        ("dev@acme.in", "dmarc"),
        ("admin@acme.in", "soa"),
    ]
    assert seen == [("_dmarc.acme.in", "TXT"), ("acme.in", "SOA")]
    assert dns_finds("acme.in", resolve=lambda n, t: []) == []


# --- crawl ------------------------------------------------------------------------------------


def _fake_fetch(responses: dict[str, tuple[int, str, str]]):
    calls: list[str] = []

    def fetch(url: str) -> tuple[int, str, str]:
        calls.append(url)
        return responses.get(url, (404, "text/html", ""))

    fetch.calls = calls  # type: ignore[attr-defined]
    return fetch


def test_crawl_paths_are_the_twelve_spec_paths():
    assert len(CRAWL_PATHS) == 12 and len(set(CRAWL_PATHS)) == 12
    assert CRAWL_PATHS[0] == "/" and "/.well-known/security.txt" in CRAWL_PATHS


def test_crawl_respects_robots_and_skips_errors():
    fake = _fake_fetch(
        {
            "https://acme.in/robots.txt": (200, "text/plain", "User-agent: *\nDisallow: /team\n"),
            "https://acme.in/about": (500, "text/html", "oops hi@acme.in"),
            "https://acme.in/contact": (
                200,
                "text/html; charset=utf-8",
                "<a href='mailto:hi@acme.in'>",
            ),
        }
    )
    finds, urls, _ = crawl("acme.in", fetch=fake)
    assert "https://acme.in/team" not in urls and "https://acme.in/team" not in fake.calls
    assert "https://acme.in/about" in urls  # requested, but its 500 body is ignored
    assert _addresses(finds) == ["hi@acme.in"]
    assert finds[0].source_url == "https://acme.in/contact"
    assert fake.calls.count("https://acme.in/robots.txt") == 1
    assert len(urls) == len(CRAWL_PATHS) - 1


def test_crawl_returns_offsite_addresses_beside_the_company_finds():
    fake = _fake_fetch(
        {
            "https://acme.in/robots.txt": (404, "", ""),
            "https://acme.in/contact": (200, "text/html", "hi@acme.in pr@xtech.in x@gmail.com"),
            "https://acme.in/about": (200, "text/html", "pr@xtech.in"),
            "https://acme.in/team": (200, "image/png", "never@xtech.in"),
        }
    )
    finds, urls, offsite = crawl("acme.in", fetch=fake)
    assert _addresses(finds) == ["hi@acme.in"]
    assert [(f.address, f.source_url) for f in offsite] == [
        ("pr@xtech.in", "https://acme.in/about"),  # first page in crawl order, deduped
    ]
    assert len(urls) == len(CRAWL_PATHS)  # off-site addresses cost no extra request


@pytest.mark.parametrize("status", [500, 503, 0])
def test_crawl_fetches_nothing_when_robots_errors_or_unreachable(status):
    fake = _fake_fetch(
        {
            "https://acme.in/robots.txt": (status, "", ""),
            "https://acme.in/": (200, "text/html", "hi@acme.in"),
        }
    )
    assert crawl("acme.in", fetch=fake) == ([], [], [])
    assert fake.calls == ["https://acme.in/robots.txt"]


def test_crawl_allows_everything_when_robots_is_404():
    fake = _fake_fetch(
        {
            "https://acme.in/robots.txt": (404, "text/html", "Disallow: /"),
            "https://acme.in/": (200, "text/html", "hi@acme.in"),
        }
    )
    finds, urls, _ = crawl("acme.in", fetch=fake)
    assert urls == [f"https://acme.in{p}" for p in CRAWL_PATHS]
    assert _addresses(finds) == ["hi@acme.in"]


def test_crawl_dedupes_across_pages_and_reads_plain_text_pages():
    fake = _fake_fetch(
        {
            "https://acme.in/": (200, "text/html", "hi@acme.in"),
            "https://acme.in/contact": (200, "text/html", "hi@acme.in"),
            "https://acme.in/.well-known/security.txt": (
                200,
                "text/plain",
                "Contact: mailto:security@acme.in\n",
            ),
        }
    )
    finds, _, _ = crawl("acme.in", fetch=fake)
    assert _addresses(finds) == ["hi@acme.in", "security@acme.in"]


def test_oversize_non_html_skipped():
    fake = _fake_fetch(
        {
            "https://acme.in/": (200, "image/png", "hi@acme.in"),
            "https://acme.in/about": (200, "image/svg+xml", "hi@acme.in"),
            "https://acme.in/team": (0, "", ""),  # default fetcher's oversize / network error
        }
    )
    finds, urls, _ = crawl("acme.in", fetch=fake)
    assert finds == [] and len(urls) == len(CRAWL_PATHS)


# --- avatar -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected"), [(200, True), (404, False), (0, None), (500, None)]
)
def test_avatar_exists_maps_status(status, expected):
    seen: list[str] = []

    def fetch(url: str) -> tuple[int, str, str]:
        seen.append(url)
        return status, "image/jpeg", ""

    assert avatar_exists(" Hi@Acme.in ", fetch=fetch) is expected
    digest = hashlib.sha256(b"hi@acme.in").hexdigest()
    assert seen == [f"https://gravatar.com/avatar/{digest}?d=404"]


# --- default fetcher (urlopen stubbed; no network) --------------------------------------------


class _Resp:
    def __init__(
        self, body: bytes, content_type: str = "text/html; charset=utf-8", status: int = 200
    ):
        self._body, self.status = body, status
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def read(self, n: int = -1) -> bytes:
        return self._body if n < 0 else self._body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def stub_urlopen(monkeypatch):
    calls: list[tuple[object, float]] = []
    state: dict[str, object] = {"result": _Resp(b"ok")}

    def fake_urlopen(req, timeout=None):
        calls.append((req, timeout))
        result = state["result"]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(sources._OPENER, "open", fake_urlopen)
    monkeypatch.setattr(sources, "_last_hit", {})
    return calls, state


def test_http_get_sends_ua_timeout_and_returns_triple(stub_urlopen):
    calls, state = stub_urlopen
    state["result"] = _Resp("caf\u00e9 hi@acme.in".encode())
    assert http_get("https://acme.in/", sleep=lambda s: None) == (
        200,
        "text/html",
        "caf\u00e9 hi@acme.in",
    )
    req, timeout = calls[0]
    assert (
        req.get_header("User-agent")
        == "unqueued-research/0.5 (+https://github.com/vighriday/unqueued)"
    )
    assert timeout == 10


def test_http_get_oversize_and_errors_collapse_to_status_zero_or_code(stub_urlopen):
    _, state = stub_urlopen
    state["result"] = _Resp(b"x" * (1_000_000 + 1))
    assert http_get("https://acme.in/a", sleep=lambda s: None) == (0, "", "")
    state["result"] = _Resp(b"x" * 1_000_000)
    assert http_get("https://acme.in/b", sleep=lambda s: None)[0] == 200
    state["result"] = urllib.error.HTTPError("https://acme.in/c", 404, "nf", Message(), None)
    assert http_get("https://acme.in/c", sleep=lambda s: None) == (404, "", "")
    state["result"] = urllib.error.URLError("boom")
    assert http_get("https://acme.in/d", sleep=lambda s: None) == (0, "", "")
    state["result"] = TimeoutError()
    assert http_get("https://acme.in/e", sleep=lambda s: None) == (0, "", "")


def test_http_get_throttles_per_host(stub_urlopen):
    slept: list[float] = []
    http_get("https://acme.in/a", sleep=slept.append)
    assert slept == []  # first hit on a host is immediate
    http_get("https://acme.in/b", sleep=slept.append)
    assert len(slept) == 1 and 0.9 < slept[0] <= 1.0
    http_get("https://other.example/", sleep=slept.append)
    assert len(slept) == 1  # a different host has its own clock


def _redirect(origin: str, target: str):
    req = urllib.request.Request(origin)
    handler = sources._SameSiteRedirects()
    args = (req, None, 302, "Found", Message(), target)
    return handler.redirect_request(*args)


@pytest.mark.parametrize(
    "target", ["https://www.acme.in/careers", "https://jobs.acme.in/x", "https://ACME.in/a"]
)
def test_redirect_to_the_same_site_is_followed(target):
    assert _redirect("https://acme.in/careers", target).full_url.lower() == target.lower()


@pytest.mark.parametrize(
    "target",
    [
        "https://jobs.lever.co/acme",
        "https://www.linkedin.com/company/acme",
        "https://acme.in.evil.example/",
        "https://notacme.in/",
    ],
)
def test_redirect_off_site_is_refused(target):
    with pytest.raises(urllib.error.URLError):
        _redirect("https://acme.in/careers", target)


def test_a_chain_is_judged_against_the_first_host_not_the_latest():
    first = urllib.request.Request("https://acme.in/a")
    hop = sources._SameSiteRedirects().redirect_request(
        first, None, 301, "Moved", Message(), "https://www.acme.in/a"
    )
    with pytest.raises(urllib.error.URLError):  # www.acme.in -> elsewhere is still off-site
        sources._SameSiteRedirects().redirect_request(
            hop, None, 301, "Moved", Message(), "https://other.example/a"
        )
    back = sources._SameSiteRedirects().redirect_request(
        hop, None, 301, "Moved", Message(), "https://acme.in/b"
    )
    assert back.full_url == "https://acme.in/b"


def test_http_get_reports_a_refused_redirect_as_status_zero(stub_urlopen):
    _, state = stub_urlopen
    state["result"] = urllib.error.URLError("off-site redirect refused")
    assert http_get("https://acme.in/careers", sleep=lambda s: None) == (0, "", "")


def test_the_opener_really_carries_the_handler():
    assert any(isinstance(h, sources._SameSiteRedirects) for h in sources._OPENER.handlers)
