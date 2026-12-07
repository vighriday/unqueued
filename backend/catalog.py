"""Read-only SQLite catalog repository and freshness evaluation."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, get_args
from urllib.parse import quote

from backend.config import (
    AFFILIATION_TTL_DAYS,
    CONTACT_TTL_DAYS,
    SIGNAL_TTL_DAYS,
    Settings,
)
from backend.errors import AppError
from backend.schemas import (
    CatalogCompaniesResponse,
    CatalogCounts,
    CatalogStatsResponse,
    CompanyFounderRef,
    CompanyListItem,
    CompanySummary,
    ContactAuditSummary,
    ContactCategory,
    ContactReceipt,
    ContactTier,
    CostEstimateSummary,
    DiscoveryListing,
    DiversityMetrics,
    EmailEngineSummary,
    EvidenceSummary,
    FounderBackground,
    MailboxStatus,
    PersonDossierResponse,
    ReceiptKind,
    SanitizedContactInfo,
    SignalSummary,
)

logger = logging.getLogger("unqueued.catalog")


def parse_iso_utc(value: str | None) -> datetime | None:
    """Parse an ISO-8601 UTC timestamp string safely."""
    if not value:
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def compute_is_stale(
    observed_at: str,
    expires_at: str | None,
    ttl_days: int,
    now: datetime,
) -> bool:
    """Compute freshness dynamically at read time without silent background mutations."""
    exp_dt = parse_iso_utc(expires_at)
    if exp_dt is not None:
        return now > exp_dt
    obs_dt = parse_iso_utc(observed_at)
    if obs_dt is None:
        return True
    return (obs_dt + timedelta(days=ttl_days)) < now


def open_readonly_connection(db_path: Path) -> sqlite3.Connection:
    """Open SQLite catalog read-only with foreign_keys enforced per connection."""
    if not db_path.exists():
        raise AppError(
            status_code=503,
            code="CATALOG_UNAVAILABLE",
            message=f"Catalog database not found at '{db_path.name}'.",
        )
    resolved = db_path.resolve()
    uri = f"file:{quote(resolved.as_posix())}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        fk_state = conn.execute("PRAGMA foreign_keys;").fetchone()
        if not fk_state or int(fk_state[0]) != 1:
            conn.close()
            raise AppError(
                status_code=503,
                code="CATALOG_INTEGRITY_ERROR",
                message="SQLite foreign_keys enforcement failed.",
            )
        return conn
    except sqlite3.Error as exc:
        # The driver message can include filesystem paths, so it stays out of the response.
        raise AppError(
            status_code=503,
            code="CATALOG_UNAVAILABLE",
            message="Unable to open the read-only catalog database.",
        ) from exc


@dataclass(frozen=True)
class AffiliationRecord:
    """Hydrated affiliation record used by dossier, ranker, and draft planner."""

    affiliation_id: str
    founder_id: str
    display_name: str
    role: str
    status: str
    background: dict[str, Any]
    company_id: str
    company_name: str
    canonical_domain: str
    city: str
    india_presence_type: str
    sector: str
    stage: str | None
    active_status: str
    company_summary: str
    selection_reason: str
    skill_tags: list[str]
    source_families: set[str]
    evidence: list[EvidenceSummary]
    signals: list[SignalSummary]
    contact: SanitizedContactInfo

    def company_embedding_text(self) -> str:
        tags = ", ".join(self.skill_tags)
        signal_titles = "; ".join(s.title for s in self.signals if not s.isStale)
        parts = [
            f"{self.company_name} ({self.sector}, {self.city})",
            self.company_summary,
            self.selection_reason,
            f"Technical tags: {tags}" if tags else "",
            f"Active signals: {signal_titles}" if signal_titles else "",
        ]
        return " | ".join(p for p in parts if p)


# Metro groupings used for hub-level maps and filters; other cities are their own hub.
HUB_BY_CITY = {"New Delhi": "Delhi NCR", "Gurugram": "Delhi NCR", "Noida": "Delhi NCR"}
SIGNAL_PRIORITY = (
    "open_role",
    "hiring_signal",
    "product_launch",
    "funding_context",
    "no_open_roles",
)


def hub_for_city(city: str) -> str:
    return HUB_BY_CITY.get(city, city)


CONTACT_GUIDANCE = {
    "published_named": "Official public source associates a named work route; domain mail configuration checked. Public app captures to .invalid sink only.",
    "published_shared": "Official company careers or shared founders/team route published; no individual founder inbox attributed.",
    "unresolved": "No published founder work email observed in permitted public sources; use official careers or company contact route.",
    "invalid": "Mail configuration invalid or affiliation retired; outreach route blocked.",
    # Keyed by tier: a row that carries one is described by it, an older row by its category.
    "verified": "The company's mail server confirmed this mailbox exists. The address is kept private; test emails go to a capture sink.",
    "published": "The founder or company published this address. It is kept private; test emails go to a capture sink.",
    "likely": "Address format learned from this company's own addresses; the mailbox couldn't be confirmed.",
    # A likely row lifted from a common pattern by an avatar (receipt format_prior): see list_active_affiliations.
    "likely_prior": "A common address pattern, backed by a public profile picture; the mailbox couldn't be confirmed.",
    "guess": "Best guess from formats common at other startups; unconfirmed.",
    "shared": "Only a shared company inbox was found.",
    "none": "No usable route found in public sources.",
    "stale": "A published address is no longer accepted by the mail server.",
}
CONTACT_TIER_LABEL = {
    "verified": "Mailbox confirmed",
    "published": "Published by the founder or company",
    "likely": "Likely address",
    "guess": "Best guess",
    "shared": "Shared company inbox only",
    "none": "No route found",
    "stale": "Published address no longer accepted",
}


def _camel(raw: dict[str, Any]) -> dict[str, Any]:
    return {re.sub(r"_([a-z0-9])", lambda m: m.group(1).upper(), k): v for k, v in raw.items()}


def _cost_estimates(engine: Any) -> CostEstimateSummary:
    """Research cost per 1,000 founders from the engine's measured minutes at INR 300/hr; the old
    1.2 min planning baseline only when the manifest has no measurement."""
    try:
        minutes = float(engine["manual_minutes_total"]) / int(engine["attempted"])
        notes = (
            f"Measured {minutes:.2f} min of research per founder at an assumed INR 300/hr; INR 0 paid APIs. "
            "A clean-IP server for blocked mail domains (about INR 500/month, assumed) is extra."
        )
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        minutes = 1.2
        notes = "Planning baseline: 1.2 min per founder at an assumed INR 300/hr; INR 0 paid APIs."
    return CostEstimateSummary(
        isAssumption=True,
        currency="INR",
        assumedHourlyRateInr=300,
        keylessHybridPer1kAttemptsInr=round(minutes * 1000 * 300 / 60),
        notes=notes,
    )


def _email_engine_summary(raw: Any) -> EmailEngineSummary | None:
    """Manifest ``email_engine_summary`` (snake_case) as the camelCase API model; None when absent."""
    if not isinstance(raw, dict) or not raw:
        return None
    try:
        return EmailEngineSummary.model_validate(
            {
                **_camel(raw),
                "mailbox": _camel(raw["mailbox"]),
                "accuracy": _camel(raw["accuracy"]),
                "accuracyWithColleagues": _camel(raw["accuracy_with_colleagues"]),
            }
        )
    except (KeyError, AttributeError, TypeError, ValueError):  # a partial or drifted manifest
        logger.warning("email_engine_summary is malformed; serving stats without it", exc_info=True)
        return None


def _receipts(raw: Any) -> list[ContactReceipt]:
    """The well-formed receipts of a known kind; anything else in the row is skipped, not a 500."""
    out = []
    for r in raw if isinstance(raw, list) else []:
        if (
            isinstance(r, dict)
            and r.get("kind") in get_args(ReceiptKind)
            and isinstance(r.get("label"), str)
            and isinstance(r.get("observedAt"), str)
        ):
            out.append(ContactReceipt(kind=r["kind"], label=r["label"], observedAt=r["observedAt"]))
    return out


def _known(value: Any, literal: Any) -> Any:
    """An evidence value that the API contract does not know is dropped, never a 500."""
    return value if value in get_args(literal) else None


class CatalogStore:
    """Stateless read-only accessor over the prebuilt SQLite catalog and manifest."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._manifest_cache: tuple[float, dict[str, Any]] | None = None

    def load_manifest(self) -> dict[str, Any]:
        """Read the release manifest, re-parsing only when the file changes on disk."""
        path = self._settings.catalog_manifest_path
        try:
            mtime = path.stat().st_mtime
        except OSError:
            self._manifest_cache = None
            return {}
        cached = self._manifest_cache
        if cached is not None and cached[0] == mtime:
            return cached[1]
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(manifest, dict):
            return {}
        self._manifest_cache = (mtime, manifest)
        return manifest

    def catalog_release(self) -> str:
        manifest = self.load_manifest()
        return str(manifest.get("release_id") or "unreleased")

    def is_ready(self) -> bool:
        try:
            conn = open_readonly_connection(self._settings.catalog_db_path)
            try:
                row = conn.execute("SELECT COUNT(*) FROM companies").fetchone()
                return bool(row and int(row[0]) > 0)
            finally:
                conn.close()
        except AppError:
            return False

    def counts_quick(self) -> tuple[int, int]:
        try:
            conn = open_readonly_connection(self._settings.catalog_db_path)
            try:
                c_row = conn.execute(
                    "SELECT COUNT(*) FROM companies WHERE active_status = 'active'"
                ).fetchone()
                a_row = conn.execute(
                    "SELECT COUNT(*) FROM affiliations WHERE status = 'current'"
                ).fetchone()
                return int(c_row[0]), int(a_row[0])
            finally:
                conn.close()
        except AppError:
            return 0, 0

    def get_stats(self) -> CatalogStatsResponse:
        conn = open_readonly_connection(self._settings.catalog_db_path)
        manifest = self.load_manifest()
        try:
            companies = conn.execute(
                "SELECT id, city, sector FROM companies WHERE active_status = 'active'"
            ).fetchall()
            founders_cnt = int(conn.execute("SELECT COUNT(*) FROM founders").fetchone()[0])
            aff_cnt = int(
                conn.execute(
                    "SELECT COUNT(*) FROM affiliations WHERE status = 'current'"
                ).fetchone()[0]
            )
            ev_rows = conn.execute(
                "SELECT subject_type, subject_id, source_family, review_status FROM evidence"
            ).fetchall()
            sig_cnt = int(conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0])
        finally:
            conn.close()

        cities: dict[str, int] = {}
        sectors: dict[str, int] = {}
        non_blr = 0
        for row in companies:
            city = str(row["city"])
            sector = str(row["sector"])
            cities[city] = cities.get(city, 0) + 1
            sectors[sector] = sectors.get(sector, 0) + 1
            if city.lower() != "bengaluru":
                non_blr += 1

        source_families: dict[str, int] = {}
        reviewed_count = 0
        for ev in ev_rows:
            if ev["review_status"] == "reviewed":
                reviewed_count += 1
            sf = str(ev["source_family"])
            source_families[sf] = source_families.get(sf, 0) + 1

        total_companies = len(companies)
        # A company counts as YC-sourced when any reviewed evidence tied to it (company,
        # founder affiliation or signal) comes from the YC directory.
        yc_company_ids = {
            rec.company_id
            for rec in self.list_active_affiliations()
            if "yc_directory" in rec.source_families
        }
        yc_companies = sum(1 for row in companies if str(row["id"]) in yc_company_ids)
        non_blr_share = round(non_blr / total_companies, 3) if total_companies else 0.0
        non_yc_share = (
            round((total_companies - yc_companies) / total_companies, 3) if total_companies else 0.0
        )

        audit_raw = manifest.get("contact_audit_summary") or {}
        audit_summary = ContactAuditSummary(
            isMeasured=bool(audit_raw.get("is_measured", False)),
            attempted=int(audit_raw.get("attempted", 0)),
            publishedNamed=int(audit_raw.get("published_named", 0)),
            publishedShared=int(audit_raw.get("published_shared", 0)),
            unresolved=int(audit_raw.get("unresolved", 0)),
            invalid=int(audit_raw.get("invalid", 0)),
            dnsValidAmongNamed=int(audit_raw.get("dns_valid_among_named", 0)),
            medianMinutesPerAttempt=(
                float(audit_raw["median_minutes_per_attempt"])
                if audit_raw.get("median_minutes_per_attempt") is not None
                else None
            ),
        )

        return CatalogStatsResponse(
            catalogRelease=str(manifest.get("release_id") or "unreleased"),
            generatedAt=str(manifest.get("generated_at") or datetime.now(UTC).isoformat()),
            counts=CatalogCounts(
                companies=total_companies,
                founders=founders_cnt,
                affiliations=aff_cnt,
                reviewedEvidence=reviewed_count,
                signals=sig_cnt,
            ),
            sourceFamilies=dict(sorted(source_families.items())),
            cities=dict(sorted(cities.items(), key=lambda kv: (-kv[1], kv[0]))),
            sectors=dict(sorted(sectors.items(), key=lambda kv: (-kv[1], kv[0]))),
            diversityMetrics=DiversityMetrics(
                nonBengaluruCompanyShare=non_blr_share,
                nonYcCompanyShare=non_yc_share,
                distinctCities=len(cities),
                distinctSourceFamilies=len(source_families),
            ),
            contactAuditSummary=audit_summary,
            emailEngine=_email_engine_summary(manifest.get("email_engine_summary")),
            costEstimates=_cost_estimates(manifest.get("email_engine_summary")),
        )

    def _hydrate_evidence(self, row: sqlite3.Row, now: datetime) -> EvidenceSummary:
        predicate = str(row["predicate"])
        if predicate == "contact_category":
            ttl = CONTACT_TTL_DAYS
        elif row["subject_type"] == "signal":
            ttl = SIGNAL_TTL_DAYS
        else:
            ttl = AFFILIATION_TTL_DAYS

        val = json.loads(str(row["value_json"]))
        summary = str(val.get("summary") or val.get("text") or predicate.replace("_", " "))
        if predicate == "contact_category":
            cat = val.get("category", "unresolved")
            dns = val.get("dns_status", "not_checked")
            summary = f"Sanitized contact observation: {cat} (DNS: {dns})"
            tier = _known(val.get("tier"), ContactTier)
            if tier:
                checked = str(val.get("checked_at") or row["observed_at"])[:10]
                summary = f"Contact: {CONTACT_TIER_LABEL[tier]} · checked {checked}"

        return EvidenceSummary(
            id=str(row["id"]),
            predicate=predicate,
            summary=summary,
            sourceUrl=str(row["source_url"]),
            sourceFamily=str(row["source_family"]),
            observedAt=str(row["observed_at"]),
            publishedAt=row["published_at"],
            expiresAt=row["expires_at"],
            isStale=compute_is_stale(str(row["observed_at"]), row["expires_at"], ttl, now),
            reviewStatus=str(row["review_status"]),
            reuseStatus=str(row["reuse_status"]),
        )

    def list_active_affiliations(self, now: datetime | None = None) -> list[AffiliationRecord]:
        now_dt = now or datetime.now(UTC)
        conn = open_readonly_connection(self._settings.catalog_db_path)
        try:
            aff_rows = conn.execute(
                """
                SELECT
                    a.id AS affiliation_id,
                    a.founder_id,
                    a.role,
                    a.status,
                    a.background_json,
                    f.display_name,
                    c.id AS company_id,
                    c.name AS company_name,
                    c.canonical_domain,
                    c.city,
                    c.india_presence_type,
                    c.sector,
                    c.stage,
                    c.active_status,
                    c.summary AS company_summary,
                    c.selection_reason,
                    c.skill_tags_json
                FROM affiliations a
                JOIN founders f ON f.id = a.founder_id
                JOIN companies c ON c.id = a.company_id
                WHERE c.active_status = 'active' AND a.status = 'current'
                ORDER BY a.id ASC
                """
            ).fetchall()

            ev_rows = conn.execute(
                """
                SELECT id, subject_type, subject_id, predicate, value_json, source_url,
                       source_family, observed_at, published_at, expires_at, review_status, reuse_status
                FROM evidence
                WHERE review_status = 'reviewed'
                ORDER BY id ASC
                """
            ).fetchall()

            sig_rows = conn.execute(
                """
                SELECT s.id, s.company_id, s.evidence_id, s.kind, s.title, s.summary,
                       s.role_tags_json, s.posted_at, s.expires_at, e.observed_at
                FROM signals s
                JOIN evidence e ON e.id = s.evidence_id
                WHERE e.review_status = 'reviewed'
                ORDER BY s.id ASC
                """
            ).fetchall()
        finally:
            conn.close()

        ev_by_key: dict[tuple[str, str], list[EvidenceSummary]] = {}
        ev_raw_val_by_aff: dict[str, dict[str, Any]] = {}
        for row in ev_rows:
            ev_obj = self._hydrate_evidence(row, now_dt)
            key = (str(row["subject_type"]), str(row["subject_id"]))
            ev_by_key.setdefault(key, []).append(ev_obj)
            if row["subject_type"] == "affiliation" and row["predicate"] == "contact_category":
                ev_raw_val_by_aff[str(row["subject_id"])] = {
                    "val": json.loads(str(row["value_json"])),
                    "observed_at": str(row["observed_at"]),
                    "expires_at": row["expires_at"],
                }

        signals_by_company: dict[str, list[SignalSummary]] = {}
        for row in sig_rows:
            sig_obj = SignalSummary(
                id=str(row["id"]),
                kind=str(row["kind"]),
                title=str(row["title"]),
                summary=str(row["summary"]),
                roleTags=list(json.loads(str(row["role_tags_json"]))),
                postedAt=row["posted_at"],
                observedAt=str(row["observed_at"]),
                expiresAt=str(row["expires_at"]),
                isStale=compute_is_stale(
                    str(row["observed_at"]), str(row["expires_at"]), SIGNAL_TTL_DAYS, now_dt
                ),
                evidenceId=str(row["evidence_id"]),
            )
            signals_by_company.setdefault(str(row["company_id"]), []).append(sig_obj)

        records: list[AffiliationRecord] = []
        for row in aff_rows:
            aff_id = str(row["affiliation_id"])
            founder_id = str(row["founder_id"])
            company_id = str(row["company_id"])

            company_evs = ev_by_key.get(("company", company_id), [])
            founder_evs = ev_by_key.get(("founder", founder_id), [])
            aff_evs = ev_by_key.get(("affiliation", aff_id), [])
            comp_signals = signals_by_company.get(company_id, [])
            signal_evs = [
                ev for sig in comp_signals for ev in ev_by_key.get(("signal", sig.id), [])
            ]

            combined_ev_map: dict[str, EvidenceSummary] = {}
            for ev in [*aff_evs, *company_evs, *founder_evs, *signal_evs]:
                combined_ev_map[ev.id] = ev

            source_families = {ev.sourceFamily for ev in combined_ev_map.values()}

            contact_meta = ev_raw_val_by_aff.get(aff_id)
            if contact_meta:
                cval = contact_meta["val"]
                cat = str(cval.get("category", "unresolved"))
                dns_st = str(cval.get("dns_status", "not_checked"))
                checked_at = str(cval.get("checked_at") or contact_meta["observed_at"])
                c_stale = compute_is_stale(
                    checked_at, contact_meta["expires_at"], CONTACT_TTL_DAYS, now_dt
                )
            else:
                cat = "unresolved"
                dns_st = "not_checked"
                checked_at = None
                c_stale = False

            if cat not in get_args(ContactCategory):  # CONTACT_GUIDANCE also holds tier names
                cat = "unresolved"

            tier = mailbox = None
            receipts: list[ContactReceipt] = []
            if contact_meta:
                tier = _known(cval.get("tier"), ContactTier)
                mailbox = _known(cval.get("mailbox"), MailboxStatus)
                receipts = _receipts(cval.get("receipts"))

            contact_info = SanitizedContactInfo(
                category=cat,  # type: ignore[arg-type]
                dnsStatus=dns_st,  # type: ignore[arg-type]
                checkedAt=checked_at,
                isStale=c_stale,
                guidance=CONTACT_GUIDANCE[
                    "likely_prior"
                    if tier == "likely" and any(r.kind == "format_prior" for r in receipts)
                    else tier or cat
                ],
                tier=tier,
                mailbox=mailbox,
                receipts=receipts,
            )

            records.append(
                AffiliationRecord(
                    affiliation_id=aff_id,
                    founder_id=founder_id,
                    display_name=str(row["display_name"]),
                    role=str(row["role"]),
                    status=str(row["status"]),
                    background=dict(json.loads(str(row["background_json"]))),
                    company_id=company_id,
                    company_name=str(row["company_name"]),
                    canonical_domain=str(row["canonical_domain"]),
                    city=str(row["city"]),
                    india_presence_type=str(row["india_presence_type"]),
                    sector=str(row["sector"]),
                    stage=row["stage"],
                    active_status=str(row["active_status"]),
                    company_summary=str(row["company_summary"]),
                    selection_reason=str(row["selection_reason"]),
                    skill_tags=list(json.loads(str(row["skill_tags_json"]))),
                    source_families=source_families,
                    evidence=list(combined_ev_map.values()),
                    signals=comp_signals,
                    contact=contact_info,
                )
            )

        return records

    def list_companies(self, now: datetime | None = None) -> CatalogCompaniesResponse:
        """Company-level view of the active catalog with founders, lead signal and discovery."""
        records = self.list_active_affiliations(now=now)
        conn = open_readonly_connection(self._settings.catalog_db_path)
        try:
            discovery_rows = conn.execute(
                """
                SELECT subject_id, value_json, source_url, source_family, observed_at
                FROM evidence
                WHERE predicate = 'discovery_listing' AND subject_type = 'company'
                  AND review_status = 'reviewed'
                ORDER BY id ASC
                """
            ).fetchall()
        finally:
            conn.close()

        discovery: dict[str, list[DiscoveryListing]] = {}
        for row in discovery_rows:
            value = json.loads(str(row["value_json"]))
            discovery.setdefault(str(row["subject_id"]), []).append(
                DiscoveryListing(
                    sourceFamily=str(row["source_family"]),
                    investor=value.get("investor"),
                    sourceUrl=str(row["source_url"]),
                    observedAt=str(row["observed_at"]),
                )
            )

        by_company: dict[str, list[AffiliationRecord]] = {}
        for rec in records:
            by_company.setdefault(rec.company_id, []).append(rec)

        items: list[CompanyListItem] = []
        for company_id, recs in by_company.items():
            head = recs[0]
            fresh = [s for s in head.signals if not s.isStale]
            fresh.sort(
                key=lambda s: SIGNAL_PRIORITY.index(s.kind) if s.kind in SIGNAL_PRIORITY else 99
            )
            families = sorted({fam for rec in recs for fam in rec.source_families})
            items.append(
                CompanyListItem(
                    id=company_id,
                    name=head.company_name,
                    canonicalDomain=head.canonical_domain,
                    city=head.city,
                    hub=hub_for_city(head.city),
                    sector=head.sector,
                    stage=head.stage,
                    indiaPresenceType=head.india_presence_type,
                    summary=head.company_summary,
                    skillTags=head.skill_tags,
                    founders=[
                        CompanyFounderRef(
                            affiliationId=rec.affiliation_id,
                            displayName=rec.display_name,
                            role=rec.role,
                            contactCategory=rec.contact.category,
                            contactTier=rec.contact.tier,
                        )
                        for rec in recs
                    ],
                    primarySignal=fresh[0] if fresh else None,
                    discovery=discovery.get(company_id, []),
                    sourceFamilies=families,
                )
            )
        items.sort(key=lambda c: c.name.lower())
        return CatalogCompaniesResponse(catalogRelease=self.catalog_release(), companies=items)

    def get_affiliation(
        self, affiliation_id: str, now: datetime | None = None
    ) -> AffiliationRecord:
        for rec in self.list_active_affiliations(now=now):
            if rec.affiliation_id == affiliation_id:
                return rec
        raise AppError(
            status_code=404,
            code="AFFILIATION_NOT_FOUND",
            message=f"Affiliation '{affiliation_id}' does not exist or is not active.",
        )

    def get_person_dossier(self, affiliation_id: str) -> PersonDossierResponse:
        rec = self.get_affiliation(affiliation_id)
        bg = rec.background
        return PersonDossierResponse(
            affiliationId=rec.affiliation_id,
            founderId=rec.founder_id,
            displayName=rec.display_name,
            role=rec.role,
            status=rec.status,
            background=FounderBackground(
                summary=str(bg.get("summary") or "Reviewed public founder profile."),
                pastEmployers=list(bg.get("pastEmployers") or []),
                institutions=list(bg.get("institutions") or []),
                interests=list(bg.get("interests") or []),
            ),
            company=CompanySummary(
                id=rec.company_id,
                name=rec.company_name,
                canonicalDomain=rec.canonical_domain,
                city=rec.city,
                indiaPresenceType=rec.india_presence_type,
                sector=rec.sector,
                stage=rec.stage,
                activeStatus=rec.active_status,
                summary=rec.company_summary,
                selectionReason=rec.selection_reason,
                skillTags=rec.skill_tags,
            ),
            contact=rec.contact,
            evidence=rec.evidence,
            signals=rec.signals,
        )

    def find_stale_or_revoked_evidence(
        self, evidence_ids: list[str], now: datetime | None = None
    ) -> list[str]:
        """Verify all cited evidence IDs exist, remain 'reviewed', and are unexpired."""
        if not evidence_ids:
            return []
        now_dt = now or datetime.now(UTC)
        conn = open_readonly_connection(self._settings.catalog_db_path)
        try:
            placeholders = ",".join("?" for _ in evidence_ids)
            rows = conn.execute(
                f"""
                SELECT id, subject_type, observed_at, expires_at, review_status
                FROM evidence
                WHERE id IN ({placeholders})
                """,
                tuple(evidence_ids),
            ).fetchall()
        finally:
            conn.close()

        by_id = {str(r["id"]): r for r in rows}
        bad: list[str] = []
        for eid in evidence_ids:
            row = by_id.get(eid)
            if row is None or str(row["review_status"]) != "reviewed":
                bad.append(eid)
                continue
            ttl = SIGNAL_TTL_DAYS if str(row["subject_type"]) == "signal" else AFFILIATION_TTL_DAYS
            if compute_is_stale(str(row["observed_at"]), row["expires_at"], ttl, now_dt):
                bad.append(eid)
        return bad
