"""Operator-only Stage 0-3 founder contact DNS audit and unit-economics calculator.

Reads private input CSV (default: data/private/contact_audit.csv), checks syntax via
email-validator and domain MX / null-MX / A fallback via dnspython (with domain cache),
writes full private audit results locally, and updates ONLY aggregate non-PII metrics
in data/seed/catalog_manifest.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import dns.resolver
from email_validator import EmailNotValidError, validate_email

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import ROOT_DIR  # noqa: E402

DEFAULT_PRIVATE_AUDIT = ROOT_DIR / "data" / "private" / "contact_audit.csv"
MANIFEST_PATH = ROOT_DIR / "data" / "seed" / "catalog_manifest.json"


def check_domain_dns(domain: str, cache: dict[str, str], timeout: float = 3.0) -> str:
    """Resolve MX / null-MX / A fallback with bounded timeout and per-domain cache."""
    d = domain.strip().lower()
    if d in cache:
        return cache[d]

    resolver = dns.resolver.Resolver()
    resolver.lifetime = timeout
    status = "timeout_unknown"
    try:
        ans = resolver.resolve(d, "MX")
        exchanges = sorted(str(r.exchange).rstrip(".") for r in ans)
        if exchanges in ([""], ["."]):
            status = "null_mx"
        elif exchanges:
            status = "valid_mx"
    except dns.resolver.NoAnswer:
        try:
            if resolver.resolve(d, "A"):
                status = "a_fallback"
        except Exception:
            status = "timeout_unknown"
    except (dns.resolver.NXDOMAIN, dns.resolver.NoNameservers):
        status = "null_mx"
    except Exception:
        status = "timeout_unknown"

    cache[d] = status
    return status


def check_syntax_and_dns(address: str | None, domain: str, cache: dict[str, str]) -> str:
    """Evaluate email syntax if an explicit public address exists, else check domain MX."""
    if address and address.strip():
        try:
            parsed = validate_email(address.strip(), check_deliverability=False)
            addr_domain = parsed.domain.lower()
            return check_domain_dns(addr_domain, cache)
        except EmailNotValidError:
            return "invalid_syntax"
    return check_domain_dns(domain, cache)


def compute_waterfall_metrics(
    rows: list[dict[str, Any]],
    hourly_labor_inr: float = 300.0,
) -> dict[str, Any]:
    """Compute N = A + S + U + I reconciliation and exact unit economics."""
    n = len(rows)
    a = sum(
        1
        for r in rows
        if r["category"] == "published_named" and r["dns_status"] in {"valid_mx", "a_fallback"}
    )
    s = sum(1 for r in rows if r["category"] == "published_shared")
    inv = sum(
        1
        for r in rows
        if r["category"] == "invalid" or r["dns_status"] in {"null_mx", "invalid_syntax"}
    )
    u = n - a - s - inv

    minutes_vals = [float(r["minutes"]) for r in rows if r.get("minutes") is not None]
    med_min = round(statistics.median(minutes_vals), 2) if minutes_vals else 1.2
    cash_total = sum(float(r.get("cash_inr") or 0.0) for r in rows)

    cost_per_attempt_inr = (med_min / 60.0) * hourly_labor_inr + (cash_total / n if n else 0.0)
    cost_per_1k_attempts = round(1000.0 * cost_per_attempt_inr, 2)
    named_yield = (a / n) if n else 0.0
    if a > 0:
        attempts_for_1k_named = math.ceil(1000.0 / named_yield)
        cost_per_1k_named = round(attempts_for_1k_named * cost_per_attempt_inr, 2)
    else:
        attempts_for_1k_named = None
        cost_per_1k_named = None

    result: dict[str, Any] = {
        "is_measured": n > 0,
        "attempted": n,
        "published_named": a,
        "published_shared": s,
        "unresolved": u,
        "invalid": inv,
        "dns_valid_among_named": a,
        "named_yield": round(named_yield, 4),
        "shared_yield": round(s / n, 4) if n else 0.0,
        "median_minutes_per_attempt": med_min,
        "cash_api_inr": round(cash_total, 2),
        "cost_per_1k_attempts_inr": cost_per_1k_attempts,
        "attempts_for_1k_named": attempts_for_1k_named,
        "cost_per_1k_named_inr": cost_per_1k_named,
    }
    # the engine's extra columns: counted only when every row carries them
    for col, key in (("tier", "tiers"), ("mailbox", "mailbox")):
        if rows and all(col in r for r in rows):
            result[key] = dict(Counter(r[col] for r in rows))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 0-3 contact DNS audit on private CSV.")
    parser.add_argument("--input", type=Path, default=DEFAULT_PRIVATE_AUDIT)
    parser.add_argument("--update-manifest", action="store_true")
    parser.add_argument("--offline-skip-dns", action="store_true")
    args = parser.parse_args(argv)

    if not args.input.exists():
        print(f"Private audit CSV not found: {args.input}", file=sys.stderr)
        return 1

    with args.input.open("r", encoding="utf-8", newline="") as f:
        raw_rows = list(csv.DictReader(f))

    dns_cache: dict[str, str] = {}
    audited_rows: list[dict[str, Any]] = []
    now_iso = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    for row in raw_rows:
        domain = row["canonical_domain"].strip().lower()
        address = row.get("observed_address", "").strip()
        cat = row.get("category", "unresolved").strip()
        if args.offline_skip_dns:
            dns_st = row.get("dns_status", "not_checked").strip() or "not_checked"
        else:
            dns_st = check_syntax_and_dns(address or None, domain, dns_cache)
            row["dns_status"] = dns_st
            row["checked_at"] = now_iso

        audited_rows.append(
            {
                "affiliation_id": row["affiliation_id"].strip(),
                "canonical_domain": domain,
                "category": cat,
                "dns_status": dns_st,
                "minutes": float(row.get("minutes") or 1.2),
                "cash_inr": float(row.get("cash_inr") or 0.0),
                **{col: row[col] for col in ("tier", "mailbox") if col in row},
            }
        )

    # Persist updated DNS status back into private CSV cleanly
    if not args.offline_skip_dns and raw_rows:
        fieldnames = list(raw_rows[0].keys())
        with args.input.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(raw_rows)

    summary = compute_waterfall_metrics(audited_rows)
    print(json.dumps(summary, indent=2))

    if args.update_manifest and MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        manifest["contact_audit_summary"] = {
            "is_measured": summary["is_measured"],
            "attempted": summary["attempted"],
            "published_named": summary["published_named"],
            "published_shared": summary["published_shared"],
            "unresolved": summary["unresolved"],
            "invalid": summary["invalid"],
            "dns_valid_among_named": summary["dns_valid_among_named"],
            "median_minutes_per_attempt": summary["median_minutes_per_attempt"],
        }
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"Updated aggregate contact_audit_summary in {MANIFEST_PATH} (zero PII).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
