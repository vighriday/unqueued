"""Founder-name parsing, address templates and local-part classification (pure functions)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from string import Formatter
from typing import Literal

TEMPLATES: tuple[str, ...] = (
    "{first}",
    "{first}.{last}",
    "{first}{last}",
    "{f}{last}",
    "{f}.{last}",
    "{first}_{last}",
    "{first}{l}",
    "{last}",
    "{last}.{first}",
)

ROLE_LOCALS: frozenset[str] = frozenset(
    {
        "founders",
        "hello",
        "contact",
        "info",
        "careers",
        "jobs",
        "team",
        "support",
        "humans",
        "business",
        "care",
        "press",
        "hr",
        "admin",
        "sales",
        "dmarc",
        "security",
        "privacy",
        "legal",
        "grievance",
        "noreply",
        "no-reply",
        "help",
        "partnerships",
        "partners",
        "investors",
        "ir",
        "media",
        "billing",
        "accounts",
        "finance",
        "enquiries",
        "enquiry",
        "inquiries",
        "office",
        "marketing",
        "events",
        "community",
        "feedback",
        "mail",
        "email",
        "notifications",
        "alerts",
        "bimi",
        "reports",
        "abuse",
        "postmaster",
        "webmaster",
        "devops",
        "it",
        "ops",
        "operations",
        "builders",
        "connect",
        "contracts",
        "dpo",
        "infosec",
        "partner",
        "whistleblower",
        "hostmaster",
        "root",
        "service",
        "people",
        "talent",
        "hiring",
        "general",
        "compliance",
        "recruit",
        "recruiting",
        "recruitment",
        "onboarding",
        "payments",
        "orders",
        "invoices",
        "accounting",
        "tax",
        "procurement",
        "vendor",
        "vendors",
        "sec",
        "soc",
        "trust",
        "safety",
        "risk",
        "audit",
    }
)
# Role words nobody writes to for outreach: machine, legal or back-office mailboxes. They are
# neither a shared route nor evidence about how the company names people.
SHARED_ROUTE_LOCALS: frozenset[str] = ROLE_LOCALS - {
    "dmarc",
    "noreply",
    "no-reply",
    "security",
    "privacy",
    "legal",
    "grievance",
    "admin",
    "billing",
    "accounts",
    "finance",
    "abuse",
    "postmaster",
    "webmaster",
    "bimi",
    "reports",
    "notifications",
    "alerts",
    "devops",
    "it",
    "ops",
    "mail",
    "email",
    "builders",
    "contracts",
    "dpo",
    "infosec",
    "whistleblower",
    "hostmaster",
    "root",
    "service",
    "compliance",
    "onboarding",
    "payments",
    "orders",
    "invoices",
    "accounting",
    "tax",
    "procurement",
    "vendor",
    "vendors",
    "sec",
    "soc",
    "trust",
    "safety",
    "risk",
    "audit",
}

_SHAPE_RE = re.compile(r"^(?:[a-z]+[._][a-z]+|[a-z]{3,})$")

LocalKind = Literal["role", "person_known", "person_shape", "other"]


@dataclass(frozen=True)
class NameParts:
    first: str
    last: str
    middle: tuple[str, ...] = ()


def name_parts(display_name: str) -> NameParts:
    """Lowercase ASCII tokens; first = first token, last = final token (empty for one token)."""
    folded = unicodedata.normalize("NFKD", display_name).encode("ascii", "ignore").decode().lower()
    tokens = [t for t in (re.sub(r"[^a-z]", "", raw) for raw in folded.split()) if t]
    if not tokens:
        return NameParts("", "", ())
    if len(tokens) == 1:
        return NameParts(tokens[0], "", ())
    return NameParts(tokens[0], tokens[-1], tuple(tokens[1:-1]))


def render(template: str, parts: NameParts) -> str | None:
    """Fill a template; None when any placeholder it needs has no value."""
    values = {
        "first": parts.first,
        "last": parts.last,
        "f": parts.first[:1],
        "l": parts.last[:1],
    }
    needed = {field for _, field, _, _ in Formatter().parse(template) if field}
    if not all(values[field] for field in needed):
        return None
    return template.format(**values)


def classify_local(
    local: str, known: dict[str, NameParts]
) -> tuple[LocalKind, str | None, str | None]:
    """Return (kind, matched person key, matched template) for an address local part."""
    local = local.lower()
    if local in ROLE_LOCALS or "dmarc" in local:  # dmarcreports, dmarcerror ...: report mailboxes
        return "role", None, None
    for key, parts in known.items():
        for template in TEMPLATES:
            if render(template, parts) == local:
                return "person_known", key, template
    if _SHAPE_RE.match(local):
        return "person_shape", None, None
    return "other", None, None
