"""Public-source address extraction: company pages, grievance officers, DNS, avatar lookup.

Every network call goes through an injectable seam: ``fetch(url) -> (status, content_type, text)``
and ``resolve(name, rtype) -> list[str]``. Seams never raise; failures come back as status 0 / [].
"""

from __future__ import annotations

import hashlib
import http.client
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from html import unescape
from typing import Literal
from urllib.parse import unquote, urlsplit
from urllib.robotparser import RobotFileParser

import dns.exception
import dns.resolver

FoundKind = Literal["site_page", "grievance_officer", "dmarc", "soa", "researcher_note"]
Fetch = Callable[[str], tuple[int, str, str]]
Resolve = Callable[[str, str], list[str]]

CRAWL_PATHS: tuple[str, ...] = (
    "/",
    "/about",
    "/team",
    "/contact",
    "/careers",
    "/privacy",
    "/privacy-policy",
    "/terms",
    "/legal",
    "/press",
    "/security.txt",
    "/.well-known/security.txt",
)

# Domains an off-site address never makes an alternate mail domain: free mail, and email/DMARC/
# transactional vendors (or error trackers) that show up on a company's pages without hosting its mail.
MAIL_EXCLUDED: frozenset[str] = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "yahoo.com",
        "yahoo.co.in",
        "yahoo.in",
        "ymail.com",
        "aol.com",
        "msn.com",
        "outlook.in",
        "live.in",
        "icloud.com",
        "proton.me",
        "protonmail.com",
        "zoho.com",
        "rediffmail.com",
        "dmarcian.com",
        "valimail.com",
        "easydmarc.com",
        "powerdmarc.com",
        "agari.com",
        "proofpoint.com",
        "mimecast.com",
        "sendgrid.net",
        "mailchimp.com",
        "mandrillapp.com",
        "amazonses.com",
        "postmarkapp.com",
        "mailgun.org",
        "mcsv.net",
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
        "sentry.io",
        "example.com",
    }
)

_ASSET_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")  # logo@2x.png

USER_AGENT = "unqueued-research/0.5 (+https://github.com/vighriday/unqueued)"
_ROBOTS_TOKEN = "unqueued-research"
_TIMEOUT_S = 10
_MAX_BYTES = 1_000_000
_MIN_GAP_S = 1.0

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CF_RE = re.compile(
    r"<(\w+)\b[^>]*?\bdata-cfemail=[\"']([0-9a-fA-F]+)[\"'][^>]*>.*?</\1\s*>", re.I | re.S
)
_MAILTO_RE = re.compile(r"<a\b[^>]*?\bhref=[\"']mailto:([^\"'?>]+)[^>]*>", re.I)
_TAG_RE = re.compile(r"<[^>]*>")
_GRIEVANCE_RE = re.compile(r"grievance\s+(?:redressal\s+)?officer", re.I)
_DMARC_TAG_RE = re.compile(r"\b(?:rua|ruf)\s*=\s*([^;]*)", re.I)
_SIZE_SUFFIX_RE = re.compile(r"!\d+[kmgt]?$", re.I)
_NAME_LEAD_RE = re.compile(r"^[\s:,\-–—|]*(?:name\s*[:\-–—]\s*)?", re.I)
_NAME_TAIL_RE = re.compile(r"[\s:,\-–—|]*(?:e-?mail(?:\s*(?:id|address))?)?[\s:,\-–—|]*$", re.I)


@dataclass(frozen=True)
class Found:
    address: str
    kind: FoundKind
    source_url: str
    context_name: str | None = None


def _dedupe(finds: list[Found]) -> list[Found]:
    """First occurrence wins per (address, kind)."""
    seen: dict[tuple[str, FoundKind], Found] = {}
    for f in finds:
        seen.setdefault((f.address, f.kind), f)
    return list(seen.values())


def _at_domain(host: str, domain: str) -> bool:
    host, domain = host.lower().rstrip("."), domain.lower()
    return host == domain or host.endswith("." + domain)


def decode_cfemail(hexstr: str) -> str:
    """Decode Cloudflare's ``data-cfemail``: first byte is the XOR key for the rest."""
    raw = bytes.fromhex(hexstr)
    return bytes(b ^ raw[0] for b in raw[1:]).decode()


def _to_text(html: str) -> str:
    """Flatten HTML to one line, keeping decoded cfemail and mailto addresses in place."""

    def cf(m: re.Match[str]) -> str:
        try:
            return f" {decode_cfemail(m.group(2))} "
        except (ValueError, IndexError):
            return " "

    s = _CF_RE.sub(cf, html)
    s = _MAILTO_RE.sub(lambda m: f" {unquote(m.group(1))} ", s)
    return re.sub(r"\s+", " ", unescape(_TAG_RE.sub(" ", s))).strip()


def _extract(html: str, url: str, domain: str) -> tuple[list[Found], list[Found]]:
    """(addresses at ``domain`` or a subdomain, addresses elsewhere minus MAIL_EXCLUDED).

    An address right after "Grievance Officer" is tagged, whichever side it falls on.
    """
    text = _to_text(html)
    ours: list[Found] = []
    offsite: list[Found] = []
    for m in _EMAIL_RE.finditer(text):
        address = m.group().lower()
        local, _, host = address.rpartition("@")
        mine = _at_domain(host, domain)
        if not mine and (
            local.endswith(_ASSET_EXTENSIONS)
            or host.endswith(_ASSET_EXTENSIONS)
            or any(_at_domain(host, d) for d in MAIL_EXCLUDED)
        ):
            continue
        kind: FoundKind = "site_page"
        name: str | None = None
        window = text[max(0, m.start() - 200) : m.start()]
        markers = list(_GRIEVANCE_RE.finditer(window))
        if markers:
            between = window[markers[-1].end() :]
            others = {e.group().lower() for e in _EMAIL_RE.finditer(between)} - {address}
            if not others:  # only the first address after the marker (mailto + text repeat it)
                kind = "grievance_officer"
                name = _NAME_TAIL_RE.sub("", _NAME_LEAD_RE.sub("", between)) or None
        (ours if mine else offsite).append(Found(address, kind, url, name))
    return _dedupe(ours), _dedupe(offsite)


def extract_from_html(html: str, url: str, domain: str) -> list[Found]:
    """Addresses at ``domain`` (or a subdomain); an address right after "Grievance Officer" is tagged."""
    return _extract(html, url, domain)[0]


def extract_offsite(html: str, url: str, domain: str) -> list[Found]:
    """Addresses at any other domain except free-mail and vendors: alternate-mail-domain evidence."""
    return _extract(html, url, domain)[1]


def parse_dmarc(txt: str, domain: str) -> list[Found]:
    """``rua``/``ruf`` mailto addresses that sit at the company domain."""
    finds = []
    for tag in _DMARC_TAG_RE.finditer(txt):
        for item in tag.group(1).split(","):
            item = _SIZE_SUFFIX_RE.sub("", item.strip())
            address = item[7:].lower() if item.lower().startswith("mailto:") else ""
            if _EMAIL_RE.fullmatch(address) and _at_domain(address.rsplit("@", 1)[1], domain):
                finds.append(Found(address, "dmarc", f"dns:TXT:_dmarc.{domain}"))
    return _dedupe(finds)


def parse_soa_rname(rname: str, domain: str) -> Found | None:
    """SOA RNAME ``admin.acme.in.`` -> ``admin@acme.in`` when the host is at the company domain."""
    m = re.fullmatch(r"((?:[^.\\]|\\.)+)\.(.+)", rname.strip().rstrip("."))
    if not m or not _at_domain(m.group(2), domain):
        return None
    local = m.group(1).replace("\\.", ".").lower()
    return Found(f"{local}@{m.group(2).lower()}", "soa", f"dns:SOA:{domain}")


# --- network seams ------------------------------------------------------------------------------

_last_hit: dict[str, float] = {}  # host -> monotonic time of the last request (1 req/s per host)


class _SameSiteRedirects(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to the first request's host or one of its subdomains.

    robots.txt was read for that host alone, and /careers -> an ATS or LinkedIn would otherwise be
    fetched unchecked and its finds labelled as the company's own site (LinkedIn is excluded).
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _at_domain(urlsplit(newurl).hostname or "", req.origin_req_host):
            raise urllib.error.URLError("off-site redirect refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameSiteRedirects)


def http_get(url: str, sleep: Callable[[float], None] = time.sleep) -> tuple[int, str, str]:
    """Default fetcher: UA, 10 s timeout, 1 MB cap, 1 req/s per host. Status 0 = failed/oversize."""
    host = urlsplit(url).netloc
    wait = _MIN_GAP_S - (time.monotonic() - _last_hit.get(host, float("-inf")))
    if wait > 0:
        sleep(wait)
    _last_hit[host] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with _OPENER.open(req, timeout=_TIMEOUT_S) as resp:
            body = resp.read(_MAX_BYTES + 1)
            if len(body) > _MAX_BYTES:
                return 0, "", ""
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.status, resp.headers.get_content_type(), body.decode(charset, "replace")
    except urllib.error.HTTPError as e:
        return e.code, "", ""
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, LookupError):
        return 0, "", ""


def _dns_resolve(name: str, rtype: str) -> list[str]:
    """TXT -> one joined string per record; anything else -> rdata text. Errors -> []."""
    try:
        answers = dns.resolver.resolve(name, rtype, lifetime=5.0)
    except dns.exception.DNSException:
        return []
    if rtype == "TXT":
        return [b"".join(r.strings).decode("utf-8", "replace") for r in answers]
    return [r.to_text() for r in answers]


# --- orchestration ------------------------------------------------------------------------------


def crawl(domain: str, fetch: Fetch | None = None) -> tuple[list[Found], list[str], list[Found]]:
    """Fetch the fixed page list, robots.txt obeyed (none if it errors).

    Returns (finds at the domain, URLs requested, off-site finds on the same pages).
    """
    fetch = fetch or http_get
    base = f"https://{domain}"
    status, _, body = fetch(f"{base}/robots.txt")
    # RFC 9309: robots.txt unreachable (status 0) or erroring (5xx) -> assume disallow
    if status == 0 or status >= 500:
        return [], [], []
    # shortcut: urllib.robotparser ignores wildcard (*, $) rules and Crawl-delay; upgrade to a
    # full RFC 9309 parser if crawling beyond the catalog
    robots = RobotFileParser()
    robots.parse(body.splitlines() if status == 200 else [])  # 4xx (e.g. 404) -> allow all
    finds: list[Found] = []
    offsite: list[Found] = []
    urls: list[str] = []
    for path in CRAWL_PATHS:
        url = base + path
        if not robots.can_fetch(_ROBOTS_TOKEN, url):
            continue
        urls.append(url)
        status, content_type, text = fetch(url)
        content_type = content_type.split(";")[0].strip().lower()
        if status == 200 and (
            content_type.startswith("text/") or content_type == "application/xhtml+xml"
        ):
            ours, elsewhere = _extract(text, url, domain)
            finds += ours
            offsite += elsewhere
    return _dedupe(finds), urls, _dedupe(offsite)


def dns_finds(domain: str, resolve: Resolve | None = None) -> list[Found]:
    """DMARC rua/ruf and SOA RNAME addresses at the company domain."""
    resolve = resolve or _dns_resolve
    finds = [f for txt in resolve(f"_dmarc.{domain}", "TXT") for f in parse_dmarc(txt, domain)]
    for soa in resolve(domain, "SOA"):
        fields = soa.split()  # "mname rname serial refresh retry expire minimum"
        found = parse_soa_rname(fields[1], domain) if len(fields) > 1 else None
        if found:
            finds.append(found)
    return _dedupe(finds)


def avatar_exists(address: str, fetch: Fetch | None = None) -> bool | None:
    """Gravatar presence for corroboration only: 200 -> True, 404 -> False, anything else None."""
    digest = hashlib.sha256(address.strip().lower().encode()).hexdigest()
    status, _, _ = (fetch or http_get)(f"https://gravatar.com/avatar/{digest}?d=404")
    return {200: True, 404: False}.get(status)
