"""Mailbox check over SMTP RCPT TO only: a session opens, asks, and quits. Nothing is ever sent.

One session per domain: EHLO, MAIL FROM:<>, a random catch-all probe, then the caller's addresses
in order (hard cap on RCPT commands, probe included). Every failure maps to "blocked" or
"not_tested", never "accepted". Throttling between domains (MIN_GAP_S) is the caller's job.
"""

from __future__ import annotations

import contextlib
import re
import secrets
import smtplib
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from scripts.email_engine.sources import _dns_resolve

MailboxResult = Literal["accepted", "rejected", "catch_all", "blocked", "not_tested"]
Provider = Literal["google", "microsoft", "zoho", "proofpoint", "other", "none"]

MIN_GAP_S = 3.0  # between domains; enforced by the caller
EHLO_NAME = "verify.unqueued.invalid"
_TIMEOUT_S = 12
_BAD_MAILBOX = re.compile(
    r"\s*5\.1\.\d"
)  # the enhanced status must lead; 5.1.x later in the text is noise
_PROVIDERS = (  # "google" covers googlemail, "outlook" covers protection.outlook
    ("google", "google"),
    ("outlook", "microsoft"),
    ("zoho", "zoho"),
    ("pphosted", "proofpoint"),
)


class SMTPLike(Protocol):
    def ehlo(self, name: str) -> tuple[int, bytes]: ...
    def mail(self, sender: str) -> tuple[int, bytes]: ...
    def rcpt(self, addr: str) -> tuple[int, bytes]: ...
    def quit(self) -> tuple[int, bytes]: ...


@dataclass
class DomainCheck:
    domain: str
    mx_host: str
    provider: Provider
    catch_all: bool | None  # None: not determined
    results: dict[str, MailboxResult]
    transcript: list[tuple[str, int, str]]  # (step, code, text); private, replies echo addresses


def classify_provider(mx: str) -> Provider:
    host = mx.lower()
    if not host:
        return "none"
    return next((name for needle, name in _PROVIDERS if needle in host), "other")


def _mx_lookup(domain: str) -> list[str]:
    """MX hosts, most preferred first. shortcut: no A-record fallback for MX-less domains."""
    records = sorted((int(p), h) for p, h in (r.split() for r in _dns_resolve(domain, "MX")))
    return [h.rstrip(".") for _, h in records]


def _connect(host: str) -> SMTPLike:
    return smtplib.SMTP(host, 25, timeout=_TIMEOUT_S)


def _classify(code: int, text: str) -> MailboxResult:
    if code in (250, 251):
        return "accepted"
    if code in (550, 551, 553) and _BAD_MAILBOX.match(text):
        return "rejected"
    return "blocked"  # 5.7.x policy, other 5xx, 4xx, or no reply at all (code 0)


def _send(
    check: DomainCheck, step: str, call: Callable[..., tuple[int, bytes]], arg: str
) -> tuple[int, str]:
    """Run one SMTP command and log it; a raised error is code 0, which classifies as blocked."""
    try:
        code, raw = call(arg)
    except Exception as exc:  # timeouts, resets, protocol errors: all just "no answer"
        check.transcript.append((step, 0, type(exc).__name__))
        return 0, ""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    check.transcript.append((step, code, text))
    return code, text


def _block_all(check: DomainCheck, targets: list[str]) -> None:
    check.results.update(dict.fromkeys(targets, "blocked"))


def _probe(domain: str) -> str:
    return f"{secrets.token_hex(7)}@{domain}"  # 14 hex chars


def _rcpt_phase(check: DomainCheck, smtp: SMTPLike, targets: list[str], max_rcpt: int) -> None:
    probe = _probe(check.domain)
    verdict = _classify(*_send(check, f"rcpt {probe}", smtp.rcpt, probe))
    if verdict == "accepted":  # the server takes any local part: nothing it says means anything
        check.catch_all = True
        check.results.update(dict.fromkeys(targets, "catch_all"))
        return
    if verdict == "blocked":
        _block_all(check, targets)
        return
    check.catch_all = False
    for sent, address in enumerate(targets, start=1):  # the probe used one RCPT
        if sent >= max_rcpt:
            break
        code, text = _send(check, f"rcpt {address}", smtp.rcpt, address)
        check.results[address] = _classify(code, text)
        if code in (0, 421):  # connection gone or server closing: ask no more
            break


def check_domain(
    domain: str,
    ordered: list[str],
    smtp_factory: Callable[[str], SMTPLike] | None = None,
    mx_lookup: Callable[[str], list[str]] | None = None,
    max_rcpt: int = 10,
) -> DomainCheck:
    """Probe ``domain`` for catch-all, then RCPT ``ordered`` (caller's priority order) up to the cap.

    ``max_rcpt`` counts the probe. Addresses at any other domain are never sent to this MX
    (they stay ``not_tested``); with ``max_rcpt <= 0`` no session is opened at all.
    """
    hosts = (mx_lookup or _mx_lookup)(domain)
    mx = hosts[0] if hosts else ""
    check = DomainCheck(
        domain, mx, classify_provider(mx), None, dict.fromkeys(ordered, "not_tested"), []
    )
    targets = [a for a in check.results if a.rpartition("@")[2].lower() == domain.lower()]
    if not mx or max_rcpt <= 0:
        return check
    try:
        smtp = (smtp_factory or _connect)(mx)
    except Exception as exc:
        check.transcript.append(("connect", 0, type(exc).__name__))
        _block_all(check, targets)
        return check
    try:
        opened = _send(check, "ehlo", smtp.ehlo, EHLO_NAME)[0] // 100 == 2
        opened = opened and _send(check, "mail", smtp.mail, "")[0] // 100 == 2  # MAIL FROM:<>
        if opened:
            _rcpt_phase(check, smtp, targets, max_rcpt)
        else:
            _block_all(check, targets)
    finally:
        with contextlib.suppress(Exception):  # the session is over either way
            smtp.quit()
    return check


def calibrate(
    positive_address: str,
    catch_all_domain: str,
    smtp_factory: Callable[[str], SMTPLike] | None = None,
    mx_lookup: Callable[[str], list[str]] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, MailboxResult]:
    """Controlled checks: a known-real address, a made-up one at its domain, a made-up one at a catch-all."""
    domain = positive_address.rpartition("@")[2]
    negative, ambiguous = _probe(domain), _probe(catch_all_domain)
    seen = check_domain(domain, [positive_address, negative], smtp_factory, mx_lookup)
    sleep(MIN_GAP_S)  # a second session: keep the gap between domains
    catch = check_domain(catch_all_domain, [ambiguous], smtp_factory, mx_lookup)
    return {
        "positive": seen.results[positive_address],
        "negative": seen.results[negative],
        "ambiguous": catch.results[ambiguous],
    }
