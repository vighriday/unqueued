"""Address-format inference: per-domain template counts, cross-domain priors, ranked candidates
and leave-one-out accuracy (pure functions)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Literal

from scripts.email_engine.names import TEMPLATES, NameParts, classify_local, render
from scripts.email_engine.sources import Found

FALLBACK_TEMPLATES: tuple[str, ...] = ("{first}", "{first}.{last}", "{first}{last}", "{f}{last}")
_ORDER = {t: i for i, t in enumerate(TEMPLATES)}
_SHAPE_TEMPLATES = {".": "{first}.{last}", "_": "{first}_{last}"}


@dataclass(frozen=True)
class Candidate:
    address: str
    template: str
    basis: Literal["domain_format", "prior"]
    evidence_count: int  # addresses seen in this domain with the template; 0 for priors


@dataclass(frozen=True)
class AccuracyReport:
    n: int
    top1: int
    top3: int
    misses: list[str]  # addresses not hit at top-1


def _rank(template: str) -> int:
    return _ORDER.get(template, len(_ORDER))


def _person_template(local: str, known: dict[str, NameParts]) -> str | None:
    kind, _, template = classify_local(local, known)
    if kind == "person_known":
        return template
    if kind == "person_shape":  # an unknown person: only a separator tells the template
        # a bare word nobody owns (builders, quokka) may be a department or a handle: no evidence
        return next((t for sep, t in _SHAPE_TEMPLATES.items() if sep in local), None)
    return None  # role / other locals say nothing about the person format


def domain_formats(finds: list[Found], known: dict[str, NameParts]) -> Counter[str]:
    """Template counts over distinct person addresses at the finds' (majority) domain."""
    addresses = dict.fromkeys(f.address.strip().lower() for f in finds if "@" in f.address)
    domains = Counter(a.rpartition("@")[2] for a in addresses)
    if not domains:
        return Counter()
    domain = domains.most_common(1)[0][0]  # ties: first seen
    counts: Counter[str] = Counter()
    for address in addresses:
        local, _, host = address.rpartition("@")
        template = _person_template(local, known) if host == domain else None
        if template:
            counts[template] += 1
    return counts


def priors(
    formats_by_domain: dict[str, Counter[str]], exclude: str | None = None
) -> list[tuple[str, float]]:
    """Share of domains (excluding ``exclude``) whose top template is T, best first."""
    tops = Counter(
        min(c, key=lambda t: (-c[t], _rank(t)))  # top template; ties by TEMPLATES order
        for d, c in formats_by_domain.items()
        if d != exclude and c
    )
    if not tops:
        return [(t, 0.0) for t in FALLBACK_TEMPLATES]
    total = sum(tops.values())
    return sorted(((t, n / total) for t, n in tops.items()), key=lambda x: (-x[1], _rank(x[0])))


def candidates(
    parts: NameParts,
    domain: str,
    domain_counts: Counter[str],
    prior: list[tuple[str, float]],
    k: int = 4,
) -> list[Candidate]:
    """Up to ``k`` distinct addresses: the domain's own formats by count, then priors, fallback, any template."""
    learned = sorted(
        (t for t, n in domain_counts.items() if n > 0), key=lambda t: (-domain_counts[t], _rank(t))
    )
    plan: list[tuple[str, Literal["domain_format", "prior"]]] = [
        (t, "domain_format") for t in learned
    ]
    plan += [(t, "prior") for t in [*(t for t, _ in prior), *FALLBACK_TEMPLATES, *TEMPLATES]]
    out: list[Candidate] = []
    seen: set[str] = set()
    for template, basis in plan:
        local = render(template, parts)
        if local is None or (address := f"{local}@{domain}") in seen:
            continue
        seen.add(address)
        out.append(
            Candidate(
                address, template, basis, domain_counts[template] if basis == "domain_format" else 0
            )
        )
        if len(out) == k:
            break
    return out


def leave_one_out(
    truth: list[tuple[str, NameParts, str]], formats_by_domain: dict[str, Counter[str]]
) -> AccuracyReport:
    """Rank candidates for each known address without its own domain's formats (nor its prior vote)."""
    top1 = top3 = 0
    misses: list[str] = []
    for domain, parts, address in truth:
        ranked = [
            c.address
            for c in candidates(parts, domain, Counter(), priors(formats_by_domain, exclude=domain))
        ]
        want = address.strip().lower()
        top1 += ranked[:1] == [want]
        top3 += want in ranked[:3]
        if ranked[:1] != [want]:
            misses.append(address)
    return AccuracyReport(len(truth), top1, top3, misses)
