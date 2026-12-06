"""Contact tiers, evidence receipts and the public sanitizer (pure functions).

Receipt labels are fixed copy keyed by kind: no scraped text, address or format ever reaches one.
``public_value`` then refuses to return anything that still contains an ``@``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from scripts.email_engine.patterns import Candidate
from scripts.email_engine.sources import Found
from scripts.email_engine.verify import MailboxResult

Tier = Literal["verified", "published", "likely", "guess", "shared", "none", "stale"]
Category = Literal["published_named", "published_shared", "unresolved"]
ReceiptKind = Literal[
    "site_page",
    "grievance_officer",
    "dmarc",
    "soa",
    "researcher_note",
    "format_evidence",
    "format_prior",
    "mailbox_accepted",
    "mailbox_rejected",
    "catch_all",
    "blocked",
    "avatar",
    "mail_domain",
]

_LABELS: dict[str, str] = {
    "site_page": "Published on the company's website",
    "grievance_officer": "Listed as the company's grievance officer contact",
    "dmarc": "Listed in the company's DMARC (email authentication) record",
    "soa": "Listed as the contact in the company's domain (DNS) records",
    "researcher_note": "Found by researching public pages",
    "format_evidence": "Address format learned from {n} other address(es) at this company",
    "format_prior": "Common address pattern (not learned from this company)",
    "mailbox_accepted": "The company's mail server confirmed this mailbox exists",
    "mailbox_rejected": "The company's mail server said this mailbox does not exist",
    "catch_all": "This server accepts every address, so the mailbox can't be confirmed",
    "blocked": "The mail server refused our check, so the mailbox is unconfirmed",
    "avatar": "A public profile picture is registered to this address",
    "mail_domain": "The company's own pages publish email on a different domain from its website",
}
_NONE_EXIST = "The mail server said none of the likely addresses exist"  # kind: mailbox_rejected
_MAILBOX_RECEIPT = {
    "accepted": "mailbox_accepted",
    "rejected": "mailbox_rejected",
    "catch_all": "catch_all",
    "blocked": "blocked",
}
_RANK = {"verified": 0, "published": 1, "likely": 2, "guess": 3}  # precedence, best first


@dataclass(frozen=True)
class Receipt:
    kind: ReceiptKind
    label: str
    observed_at: str


@dataclass
class Decision:
    tier: Tier
    best_address: str | None
    category: Category
    mailbox_status: MailboxResult
    receipts: list[Receipt]


def decide(
    founder_published: list[Found],
    shared: list[Found],
    cands: list[Candidate],
    mailbox: dict[str, MailboxResult],
    catch_all: bool | None | dict[str, bool | None],
    observed_at: str,
    avatar: dict[str, bool | None] | None = None,
    mail_domain: bool = False,
) -> Decision:
    """One tier per affiliation. ``cands`` arrive best first (website domain, then alternates); ties
    on tier keep that order. ``catch_all`` is one answer, or per mail domain when a company has an
    alternate one. ``mail_domain``: an alternate mail domain was found for the company, so the trail
    says so on every founder there, whichever address ended up best."""
    avatar = avatar or {}

    def catches(address: str) -> bool | None:
        return (
            catch_all.get(address.rpartition("@")[2]) if isinstance(catch_all, dict) else catch_all
        )

    def status(address: str) -> MailboxResult:
        return mailbox.get(address) or ("catch_all" if catches(address) else "not_tested")

    def accepted(address: str) -> bool:  # an every-address server confirms nothing
        return status(address) == "accepted" and catches(address) is not True

    published = list(dict.fromkeys(f.address for f in founder_published))
    routes = [f for f in shared if status(f.address) != "rejected"]  # a dead role route is no route
    options: list[tuple[Tier, str, Candidate | None]] = [
        ("verified" if accepted(a) else "published", a, None)
        for a in published
        if status(a) != "rejected"
    ]
    for c in cands:
        if c.address in published or status(c.address) == "rejected":
            continue
        if accepted(c.address):
            tier: Tier = "verified"
        elif c.basis == "domain_format" or avatar.get(c.address) is True:  # a prior is no evidence
            tier = "likely"
        else:
            tier = "guess"
        options.append((tier, c.address, c))

    # candidates were asked about and the server refused every one: say so, don't call it untested
    refused = bool(cands) and not options and not published

    best: str | None
    cand: Candidate | None
    if options:
        tier, best, cand = min(options, key=lambda o: _RANK[o[0]])
    elif published:  # every published address was rejected and nothing else is usable
        tier, best, cand = "stale", published[0], None
    elif routes:
        tier, best, cand = "shared", routes[0].address, None
    else:
        tier, best, cand = "none", None, None

    state = status(best) if best else ("rejected" if refused else "not_tested")
    kinds = ["mail_domain"] if mail_domain else []
    kinds += dict.fromkeys(f.kind for f in (*founder_published, *routes) if f.address == best)
    if cand:  # how the address was guessed: from this company's own addresses, or only a prior
        kinds.append("format_evidence" if cand.basis == "domain_format" else "format_prior")
    if best and state in _MAILBOX_RECEIPT:  # no best address: the refused-all receipt below
        kinds.append(_MAILBOX_RECEIPT[state])
    if cand and tier != "verified" and avatar.get(cand.address) is True:
        kinds.append("avatar")
    n = cand.evidence_count if cand else 0
    receipts = [Receipt(k, _LABELS[k].format(n=n), observed_at) for k in kinds]
    if refused:  # also explains why a shared route is shown instead of a founder address
        receipts.append(Receipt("mailbox_rejected", _NONE_EXIST, observed_at))

    category: Category = (
        "published_named" if published else "published_shared" if routes else "unresolved"
    )
    return Decision(tier, best, category, state, receipts)


def _reject_addresses(value: Any) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            _reject_addresses(k)
            _reject_addresses(v)
    elif isinstance(value, list | tuple):
        for v in value:
            _reject_addresses(v)
    elif isinstance(value, str) and "@" in value:
        raise ValueError("public evidence must not contain an address")  # never echo the value


def public_value(decision: Decision, dns_status: str, checked_at: str, method: str) -> dict:
    """The evidence value_json: no address, no format. Raises ValueError if any string has an ``@``."""
    value = {
        "category": decision.category,
        "dns_status": dns_status,
        "checked_at": checked_at,
        "method": method,
        "tier": decision.tier,
        "mailbox": decision.mailbox_status,
        "receipts": [
            {"kind": r.kind, "label": r.label, "observedAt": r.observed_at}
            for r in decision.receipts
        ],
    }
    _reject_addresses(value)
    return value
