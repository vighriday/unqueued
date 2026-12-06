"""Offline catalog CSV validator, SQLite compiler, and FastEmbed vector builder."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import ROOT_DIR, Settings  # noqa: E402
from backend.embeddings import validate_and_normalize_vectors  # noqa: E402

SEED_DIR = ROOT_DIR / "data" / "seed"
DEFAULT_REJECTED_PATH = ROOT_DIR / "data" / "rejected_rows.json"

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$")
URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)

VALID_PRESENCE = {"india_hq", "india_team_and_hiring", "india_r_and_d"}
VALID_ACTIVE_STATUS = {"active", "inactive", "acquired"}
VALID_AFF_STATUS = {"current", "former", "disputed"}
VALID_SUBJECT_TYPES = {"company", "founder", "affiliation", "signal"}
VALID_REVIEW_STATUS = {"reviewed", "pending", "disputed", "revoked"}
VALID_REUSE_STATUS = {
    "official_public_paraphrase",
    "portfolio_discovery_only",
    "open_license",
    "restricted",
}
VALID_SOURCE_FAMILIES = {"company_official", "vc_portfolio", "yc_directory"}
# Company-designated applicant tracking systems count as official company sources.
COMPANY_ATS_HOSTS = frozenset(
    {"jobs.ashbyhq.com", "jobs.lever.co", "boards.greenhouse.io", "job-boards.greenhouse.io"}
)
YC_HOSTS = frozenset({"ycombinator.com"})
VC_PORTFOLIO_HOSTS = frozenset(
    {
        "blume.vc",
        "peakxv.com",
        "antler.co",
        "accel.com",
        "elevationcapital.com",
        "lsvp.com",
        "kalaari.com",
        "stellarisvp.com",
        "chiratae.com",
        "z47.com",
        "primevp.in",
        "together.fund",
        "3one4capital.com",
        "sequoiacap.com",
        "matrixpartners.in",
        "nexusvp.com",
        "lightspeedindia.com",
        "speciale.vc",
        "100x.vc",
        "iancapital.in",
    }
)
DISCOVERY_PREDICATE = "discovery_listing"
VALID_SIGNAL_KINDS = {
    "open_role",
    "hiring_signal",
    "product_launch",
    "funding_context",
    "no_open_roles",
}

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = DELETE;

CREATE TABLE companies (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    canonical_domain TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL,
    india_presence_type TEXT NOT NULL CHECK (
        india_presence_type IN ('india_hq', 'india_team_and_hiring', 'india_r_and_d')
    ),
    sector TEXT NOT NULL,
    stage TEXT,
    active_status TEXT NOT NULL CHECK (active_status IN ('active', 'inactive', 'acquired')),
    summary TEXT NOT NULL,
    selection_reason TEXT NOT NULL,
    skill_tags_json TEXT NOT NULL
);

CREATE TABLE founders (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE affiliations (
    id TEXT PRIMARY KEY,
    founder_id TEXT NOT NULL REFERENCES founders(id) ON DELETE RESTRICT,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    role TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('current', 'former', 'disputed')),
    background_json TEXT NOT NULL,
    UNIQUE(founder_id, company_id, role)
);

CREATE TABLE evidence (
    id TEXT PRIMARY KEY,
    subject_type TEXT NOT NULL CHECK (
        subject_type IN ('company', 'founder', 'affiliation', 'signal')
    ),
    subject_id TEXT NOT NULL,
    predicate TEXT NOT NULL,
    value_json TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_family TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    published_at TEXT,
    expires_at TEXT,
    review_status TEXT NOT NULL CHECK (
        review_status IN ('reviewed', 'pending', 'disputed', 'revoked')
    ),
    reuse_status TEXT NOT NULL CHECK (
        reuse_status IN ('official_public_paraphrase', 'portfolio_discovery_only', 'open_license', 'restricted')
    )
);

CREATE TABLE signals (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    evidence_id TEXT NOT NULL REFERENCES evidence(id) ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK (
        kind IN ('open_role', 'hiring_signal', 'product_launch', 'funding_context', 'no_open_roles')
    ),
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    role_tags_json TEXT NOT NULL,
    posted_at TEXT,
    expires_at TEXT NOT NULL,
    UNIQUE(company_id, evidence_id)
);

CREATE INDEX idx_affiliations_company_status ON affiliations(company_id, status);
CREATE INDEX idx_evidence_subject_review ON evidence(subject_type, subject_id, review_status);
CREATE INDEX idx_signals_company_expires ON signals(company_id, expires_at);
"""


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing seed CSV: {path}")
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _valid_iso(raw: str) -> bool:
    if not raw.strip():
        return False
    try:
        datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _host_within(host: str, domains: set[str] | frozenset[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def source_family_mismatch(family: str, url: str, company_domains: set[str]) -> str | None:
    """Return a reason when ``source_family`` does not describe the host of ``source_url``.

    The family records where the evidence itself was read, not how the company was found;
    discovery provenance gets its own ``discovery_listing`` evidence row.
    """
    host = (urlparse(url).hostname or "").lower()
    if family not in VALID_SOURCE_FAMILIES:
        return f"Unknown source_family '{family}'."
    if family == "company_official":
        if _host_within(host, company_domains) or host in COMPANY_ATS_HOSTS:
            return None
        return f"company_official source '{host}' is not on the company domain or a known ATS."
    allowed = YC_HOSTS if family == "yc_directory" else VC_PORTFOLIO_HOSTS
    if _host_within(host, allowed):
        return None
    return f"{family} source '{host}' is not a recognised {family.replace('_', ' ')} host."


def _has_email_literal(row: dict[str, str]) -> str | None:
    for col, val in row.items():
        if val and EMAIL_RE.search(val):
            return f"Column '{col}' contains email-like string forbidden in public seed."
    return None


def validate_seed_directory(
    seed_dir: Path,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Validate all 5 CSVs cleanly, returning accepted rows per table and rejection items."""
    rejections: list[dict[str, Any]] = []
    accepted: dict[str, list[dict[str, Any]]] = {
        "companies": [],
        "founders": [],
        "affiliations": [],
        "evidence": [],
        "signals": [],
    }

    def reject(table: str, row_num: int, record_id: str, code: str, message: str) -> None:
        rejections.append(
            {
                "table": table,
                "row_number": row_num,
                "record_id": record_id,
                "error_code": code,
                "message": message,
            }
        )

    # 1. Companies
    company_ids: set[str] = set()
    seen_domains: set[str] = set()
    company_domain: dict[str, str] = {}
    for idx, row in enumerate(_read_csv(seed_dir / "companies.csv"), start=2):
        cid = row.get("id", "").strip()
        if pii_err := _has_email_literal(row):
            reject("companies", idx, cid, "FORBIDDEN_EMAIL_LITERAL", pii_err)
            continue
        domain = row.get("canonical_domain", "").strip().lower()
        presence = row.get("india_presence_type", "").strip()
        active_st = row.get("active_status", "").strip()
        try:
            tags = json.loads(row.get("skill_tags_json", "[]"))
            assert isinstance(tags, list) and all(isinstance(x, str) and x.strip() for x in tags)
        except Exception:
            reject(
                "companies",
                idx,
                cid,
                "INVALID_JSON",
                "skill_tags_json must be a JSON string array.",
            )
            continue

        if not cid or cid in company_ids:
            reject(
                "companies", idx, cid, "INVALID_OR_DUPLICATE_ID", "Company id missing or duplicate."
            )
            continue
        if not DOMAIN_RE.match(domain) or domain in seen_domains:
            reject(
                "companies",
                idx,
                cid,
                "INVALID_OR_DUPLICATE_DOMAIN",
                f"Invalid or duplicate domain '{domain}'.",
            )
            continue
        if presence not in VALID_PRESENCE or active_st not in VALID_ACTIVE_STATUS:
            reject(
                "companies",
                idx,
                cid,
                "INVALID_ENUM",
                "Invalid india_presence_type or active_status.",
            )
            continue

        company_ids.add(cid)
        seen_domains.add(domain)
        company_domain[cid] = domain
        accepted["companies"].append(
            {
                "id": cid,
                "name": row["name"].strip(),
                "canonical_domain": domain,
                "city": row["city"].strip(),
                "india_presence_type": presence,
                "sector": row["sector"].strip(),
                "stage": row.get("stage", "").strip() or None,
                "active_status": active_st,
                "summary": row["summary"].strip(),
                "selection_reason": row["selection_reason"].strip(),
                "skill_tags_json": json.dumps([t.strip() for t in tags]),
            }
        )

    # 2. Founders
    founder_ids: set[str] = set()
    for idx, row in enumerate(_read_csv(seed_dir / "founders.csv"), start=2):
        fid = row.get("id", "").strip()
        name = row.get("display_name", "").strip()
        if pii_err := _has_email_literal(row):
            reject("founders", idx, fid, "FORBIDDEN_EMAIL_LITERAL", pii_err)
            continue
        if not fid or fid in founder_ids or not name:
            reject(
                "founders",
                idx,
                fid,
                "INVALID_FOUNDER",
                "Founder id missing/duplicate or name blank.",
            )
            continue
        founder_ids.add(fid)
        accepted["founders"].append({"id": fid, "display_name": name})

    # 3. Affiliations
    aff_ids: set[str] = set()
    aff_company: dict[str, str] = {}
    founder_companies: dict[str, set[str]] = {}
    current_pairs: set[tuple[str, str]] = set()
    for idx, row in enumerate(_read_csv(seed_dir / "affiliations.csv"), start=2):
        aid = row.get("id", "").strip()
        if pii_err := _has_email_literal(row):
            reject("affiliations", idx, aid, "FORBIDDEN_EMAIL_LITERAL", pii_err)
            continue
        fid = row.get("founder_id", "").strip()
        cid = row.get("company_id", "").strip()
        role = row.get("role", "").strip()
        status = row.get("status", "").strip()
        if not aid or aid in aff_ids:
            reject(
                "affiliations",
                idx,
                aid,
                "INVALID_OR_DUPLICATE_ID",
                "Affiliation id missing or duplicate.",
            )
            continue
        if fid not in founder_ids or cid not in company_ids:
            reject(
                "affiliations",
                idx,
                aid,
                "DANGLING_FK",
                f"Missing founder '{fid}' or company '{cid}'.",
            )
            continue
        if status not in VALID_AFF_STATUS or not role:
            reject(
                "affiliations",
                idx,
                aid,
                "INVALID_ENUM",
                "Invalid affiliation status or blank role.",
            )
            continue
        if status == "current":
            if (fid, cid) in current_pairs:
                reject(
                    "affiliations",
                    idx,
                    aid,
                    "DUPLICATE_CURRENT_AFFILIATION",
                    f"Duplicate 'current' affiliation for founder '{fid}' at company '{cid}'.",
                )
                continue
            current_pairs.add((fid, cid))
        try:
            bg = json.loads(row.get("background_json", "{}"))
            assert isinstance(bg, dict)
        except Exception:
            reject(
                "affiliations", idx, aid, "INVALID_JSON", "background_json must be a JSON object."
            )
            continue

        aff_ids.add(aid)
        aff_company[aid] = cid
        founder_companies.setdefault(fid, set()).add(cid)
        accepted["affiliations"].append(
            {
                "id": aid,
                "founder_id": fid,
                "company_id": cid,
                "role": role,
                "status": status,
                "background_json": json.dumps(bg),
            }
        )

    # Pre-read signals IDs so signal-subject evidence validates cleanly, then cross-check signals.
    raw_signals = _read_csv(seed_dir / "signals.csv")
    candidate_signal_ids = {r.get("id", "").strip() for r in raw_signals if r.get("id", "").strip()}
    signal_company = {r.get("id", "").strip(): r.get("company_id", "").strip() for r in raw_signals}

    def subject_company_domains(stype: str, sid: str) -> set[str]:
        if stype == "company":
            cids = {sid}
        elif stype == "affiliation":
            cids = {aff_company.get(sid, "")}
        elif stype == "signal":
            cids = {signal_company.get(sid, "")}
        else:
            cids = founder_companies.get(sid, set())
        return {company_domain[c] for c in cids if c in company_domain}

    # 4. Evidence
    ev_ids: set[str] = set()
    for idx, row in enumerate(_read_csv(seed_dir / "evidence.csv"), start=2):
        eid = row.get("id", "").strip()
        if pii_err := _has_email_literal(row):
            reject("evidence", idx, eid, "FORBIDDEN_EMAIL_LITERAL", pii_err)
            continue
        stype = row.get("subject_type", "").strip()
        sid = row.get("subject_id", "").strip()
        url = row.get("source_url", "").strip()
        rev_st = row.get("review_status", "").strip()
        reuse_st = row.get("reuse_status", "").strip()
        obs = row.get("observed_at", "").strip()
        pub = row.get("published_at", "").strip() or None
        exp = row.get("expires_at", "").strip() or None

        if not eid or eid in ev_ids:
            reject(
                "evidence", idx, eid, "INVALID_OR_DUPLICATE_ID", "Evidence id missing or duplicate."
            )
            continue
        if stype not in VALID_SUBJECT_TYPES:
            reject("evidence", idx, eid, "INVALID_SUBJECT_TYPE", f"Unknown subject_type '{stype}'.")
            continue

        valid_targets = {
            "company": company_ids,
            "founder": founder_ids,
            "affiliation": aff_ids,
            "signal": candidate_signal_ids,
        }[stype]
        if sid not in valid_targets:
            reject(
                "evidence",
                idx,
                eid,
                "DANGLING_SUBJECT_REFERENCE",
                f"subject_type='{stype}' references missing id '{sid}'.",
            )
            continue

        if not URL_RE.match(url):
            reject("evidence", idx, eid, "INVALID_URL", f"Unsafe or malformed source_url '{url}'.")
            continue
        if rev_st not in VALID_REVIEW_STATUS or reuse_st not in VALID_REUSE_STATUS:
            reject("evidence", idx, eid, "INVALID_STATUS", "Invalid review_status or reuse_status.")
            continue
        family = row.get("source_family", "").strip()
        if family_err := source_family_mismatch(family, url, subject_company_domains(stype, sid)):
            reject("evidence", idx, eid, "SOURCE_FAMILY_MISMATCH", family_err)
            continue
        predicate = row.get("predicate", "").strip()
        if predicate == DISCOVERY_PREDICATE and (
            stype != "company" or family == "company_official"
        ):
            reject(
                "evidence",
                idx,
                eid,
                "INVALID_DISCOVERY_LISTING",
                "discovery_listing rows must target a company and cite a portfolio or directory.",
            )
            continue
        if not _valid_iso(obs) or (pub and not _valid_iso(pub)) or (exp and not _valid_iso(exp)):
            reject("evidence", idx, eid, "INVALID_TIMESTAMP", "Invalid ISO-8601 timestamp field.")
            continue
        try:
            val_obj = json.loads(row.get("value_json", "{}"))
            assert isinstance(val_obj, dict)
        except Exception:
            reject("evidence", idx, eid, "INVALID_JSON", "value_json must be a JSON object.")
            continue

        ev_ids.add(eid)
        accepted["evidence"].append(
            {
                "id": eid,
                "subject_type": stype,
                "subject_id": sid,
                "predicate": predicate,
                "value_json": json.dumps(val_obj),
                "source_url": url,
                "source_family": family,
                "observed_at": obs,
                "published_at": pub,
                "expires_at": exp,
                "review_status": rev_st,
                "reuse_status": reuse_st,
            }
        )

    # 5. Signals
    sig_ids: set[str] = set()
    for idx, row in enumerate(raw_signals, start=2):
        sid = row.get("id", "").strip()
        if pii_err := _has_email_literal(row):
            reject("signals", idx, sid, "FORBIDDEN_EMAIL_LITERAL", pii_err)
            continue
        cid = row.get("company_id", "").strip()
        eid = row.get("evidence_id", "").strip()
        kind = row.get("kind", "").strip()
        posted = row.get("posted_at", "").strip() or None
        exp = row.get("expires_at", "").strip()
        if not sid or sid in sig_ids:
            reject(
                "signals", idx, sid, "INVALID_OR_DUPLICATE_ID", "Signal id missing or duplicate."
            )
            continue
        if cid not in company_ids or eid not in ev_ids:
            reject(
                "signals", idx, sid, "DANGLING_FK", f"Missing company '{cid}' or evidence '{eid}'."
            )
            continue
        if kind not in VALID_SIGNAL_KINDS:
            reject("signals", idx, sid, "INVALID_SIGNAL_KIND", f"Invalid signal kind '{kind}'.")
            continue
        if not _valid_iso(exp) or (posted and not _valid_iso(posted)):
            reject(
                "signals", idx, sid, "INVALID_TIMESTAMP", "Invalid signal posted_at or expires_at."
            )
            continue
        try:
            rtags = json.loads(row.get("role_tags_json", "[]"))
            assert isinstance(rtags, list) and all(isinstance(x, str) for x in rtags)
        except Exception:
            reject("signals", idx, sid, "INVALID_JSON", "role_tags_json must be JSON string array.")
            continue

        sig_ids.add(sid)
        accepted["signals"].append(
            {
                "id": sid,
                "company_id": cid,
                "evidence_id": eid,
                "kind": kind,
                "title": row["title"].strip(),
                "summary": row["summary"].strip(),
                "role_tags_json": json.dumps([t.strip() for t in rtags if t.strip()]),
                "posted_at": posted,
                "expires_at": exp,
            }
        )

    return accepted, rejections


def build_sqlite_catalog(accepted: dict[str, list[dict[str, Any]]], target_db: Path) -> None:
    """Compile accepted rows into a staging SQLite DB with DELETE journal + backup swap."""
    target_db.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = Path(tmpdir) / "staging_catalog.db"
        src_conn = sqlite3.connect(str(tmp_db))
        try:
            src_conn.execute("PRAGMA foreign_keys = ON;")
            src_conn.execute("PRAGMA journal_mode = DELETE;")
            src_conn.executescript(SCHEMA_SQL)

            with src_conn:
                src_conn.executemany(
                    """
                    INSERT INTO companies (
                        id, name, canonical_domain, city, india_presence_type, sector, stage,
                        active_status, summary, selection_reason, skill_tags_json
                    ) VALUES (
                        :id, :name, :canonical_domain, :city, :india_presence_type, :sector, :stage,
                        :active_status, :summary, :selection_reason, :skill_tags_json
                    )
                    """,
                    accepted["companies"],
                )
                src_conn.executemany(
                    "INSERT INTO founders (id, display_name) VALUES (:id, :display_name)",
                    accepted["founders"],
                )
                src_conn.executemany(
                    """
                    INSERT INTO affiliations (id, founder_id, company_id, role, status, background_json)
                    VALUES (:id, :founder_id, :company_id, :role, :status, :background_json)
                    """,
                    accepted["affiliations"],
                )
                src_conn.executemany(
                    """
                    INSERT INTO evidence (
                        id, subject_type, subject_id, predicate, value_json, source_url,
                        source_family, observed_at, published_at, expires_at, review_status, reuse_status
                    ) VALUES (
                        :id, :subject_type, :subject_id, :predicate, :value_json, :source_url,
                        :source_family, :observed_at, :published_at, :expires_at, :review_status, :reuse_status
                    )
                    """,
                    accepted["evidence"],
                )
                src_conn.executemany(
                    """
                    INSERT INTO signals (
                        id, company_id, evidence_id, kind, title, summary, role_tags_json, posted_at, expires_at
                    ) VALUES (
                        :id, :company_id, :evidence_id, :kind, :title, :summary, :role_tags_json, :posted_at, :expires_at
                    )
                    """,
                    accepted["signals"],
                )

            integrity = src_conn.execute("PRAGMA integrity_check;").fetchone()
            fk_violations = src_conn.execute("PRAGMA foreign_key_check;").fetchall()
            if not integrity or integrity[0] != "ok" or fk_violations:
                raise RuntimeError(
                    f"Catalog SQLite integrity check failed: {integrity}, fk={fk_violations}"
                )

            swap_tmp = target_db.with_suffix(".db.tmp")
            if swap_tmp.exists():
                swap_tmp.unlink()
            dst_conn = sqlite3.connect(str(swap_tmp))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        finally:
            src_conn.close()

        swap_tmp.replace(target_db)


def build_vectors(
    accepted: dict[str, list[dict[str, Any]]], release_id: str, settings: Settings
) -> bool:
    """Precompute L2-normalized company vectors via FastEmbed."""
    try:
        import fastembed  # noqa: PLC0415
    except ImportError:
        print("FastEmbed not installed; skipping vector build.", file=sys.stderr)
        return False

    companies = [c for c in accepted["companies"] if c["active_status"] == "active"]
    sigs_by_comp: dict[str, list[str]] = {}
    for s in accepted["signals"]:
        sigs_by_comp.setdefault(s["company_id"], []).append(s["title"])

    company_ids: list[str] = []
    texts: list[str] = []
    for c in companies:
        cid = c["id"]
        tags = ", ".join(json.loads(c["skill_tags_json"]))
        st = "; ".join(sigs_by_comp.get(cid, []))
        parts = [
            f"{c['name']} ({c['sector']}, {c['city']})",
            c["summary"],
            c["selection_reason"],
            f"Technical tags: {tags}" if tags else "",
            f"Active signals: {st}" if st else "",
        ]
        company_ids.append(cid)
        texts.append(" | ".join(p for p in parts if p))

    cache_dir = settings.model_cache_dir
    local_only = cache_dir.exists() and any(cache_dir.iterdir())
    model = fastembed.TextEmbedding(
        model_name=settings.model_name,
        cache_dir=str(cache_dir),
        local_files_only=local_only,
    )
    vecs = validate_and_normalize_vectors(
        np.asarray(list(model.embed(texts)), dtype=np.float32), 384
    )
    settings.vectors_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        settings.vectors_path,
        catalog_release=np.array(release_id),
        model_id=np.array(settings.model_name),
        company_ids=np.array(company_ids),
        vectors=vecs,
    )
    return True


def write_manifest(
    seed_dir: Path,
    accepted: dict[str, list[dict[str, Any]]],
    rejections: list[dict[str, Any]],
) -> str:
    """Compute SHA-256 hashes and write deterministic catalog_manifest.json."""
    csv_names = ["companies.csv", "founders.csv", "affiliations.csv", "evidence.csv", "signals.csv"]
    file_hashes: dict[str, str] = {}
    combined = hashlib.sha256()
    for name in csv_names:
        # Hash LF-normalised bytes so Windows (CRLF checkout) and Linux builds agree.
        raw = (seed_dir / name).read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(raw).hexdigest()
        file_hashes[name] = digest
        combined.update(digest.encode("ascii"))

    manifest_path = seed_dir / "catalog_manifest.json"
    existing_audit: dict[str, Any] = {}
    existing_engine: dict[str, Any] = {}
    counts_dict = {k: len(v) for k, v in accepted.items()}
    source_families = sorted({ev["source_family"] for ev in accepted["evidence"]})
    cities = sorted({c["city"] for c in accepted["companies"]})

    if manifest_path.exists():
        try:
            existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            existing_audit = existing_manifest.get("contact_audit_summary", {})
            existing_engine = existing_manifest.get("email_engine_summary", {})
            if (
                existing_manifest.get("importer_version") == "0.3.0"
                and existing_manifest.get("file_sha256") == file_hashes
                and existing_manifest.get("counts") == counts_dict
                and existing_manifest.get("rejected_count") == len(rejections)
                and existing_manifest.get("source_families") == source_families
                and existing_manifest.get("cities") == cities
                and isinstance(existing_manifest.get("release_id"), str)
                and existing_manifest["release_id"]
            ):
                return str(existing_manifest["release_id"])
        except Exception:
            existing_audit, existing_engine = {}, {}

    # Content-addressed release: the date is the newest observation in the data, never the
    # build clock, so rebuilding identical CSVs on any machine or day yields the same release.
    latest_observed = max(
        (ev["observed_at"] for ev in accepted["evidence"]), default="1970-01-01T00:00:00Z"
    )
    release_id = f"rel_{latest_observed[:10].replace('-', '')}_{combined.hexdigest()[:8]}"
    manifest = {
        "release_id": release_id,
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "importer_version": "0.3.0",
        "file_sha256": file_hashes,
        "counts": counts_dict,
        "rejected_count": len(rejections),
        "source_families": source_families,
        "cities": cities,
        "license_terms_reviewed": True,
        "contact_audit_summary": existing_audit,
    }
    if existing_engine:  # written by scripts/find_emails.py; the importer only carries it over
        manifest["email_engine_summary"] = existing_engine
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return release_id


def export_static_snapshot(settings: Settings, output_path: Path) -> None:
    """Export sanitized read-only catalog JSON for optional static preview fallback."""
    from backend.catalog import CatalogStore  # noqa: PLC0415

    store = CatalogStore(settings)
    stats = store.get_stats().model_dump()
    affiliations = store.list_active_affiliations()
    dossiers = [store.get_person_dossier(rec.affiliation_id).model_dump() for rec in affiliations]
    payload = {
        "static_replay": True,
        "generated_at": stats["generatedAt"],
        "catalogRelease": stats["catalogRelease"],
        "stats": stats,
        "companies": store.list_companies().model_dump()["companies"],
        "dossiers": dossiers,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate seed CSVs and build Unqueued catalog.")
    parser.add_argument("--seed-dir", type=Path, default=SEED_DIR)
    parser.add_argument(
        "--check-only", action="store_true", help="Validate CSVs without writing DB."
    )
    parser.add_argument(
        "--build-vectors", action="store_true", help="Precompute FastEmbed vectors."
    )
    parser.add_argument("--strict", action="store_true", help="Fail if any CSV row was rejected.")
    parser.add_argument(
        "--export-static",
        type=Path,
        default=None,
        help="Optional path to export sanitized static replay JSON.",
    )
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    accepted, rejections = validate_seed_directory(args.seed_dir)

    report = {
        "checked_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "summary": {
            "accepted": {k: len(v) for k, v in accepted.items()},
            "rejected_count": len(rejections),
        },
        "rejections": rejections,
    }

    if not args.check_only:
        DEFAULT_REJECTED_PATH.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_REJECTED_PATH.write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
        )

    print(
        f"Catalog validation: companies={len(accepted['companies'])}, "
        f"founders={len(accepted['founders'])}, affiliations={len(accepted['affiliations'])}, "
        f"evidence={len(accepted['evidence'])}, signals={len(accepted['signals'])}, "
        f"rejected={len(rejections)}"
    )

    if rejections:
        for rej in rejections[:10]:
            print(
                f"  REJECT [{rej['table']}:{rej['row_number']}] {rej['error_code']}: {rej['message']}"
            )
        if args.strict:
            return 1

    if len(accepted["companies"]) == 0 or len(accepted["affiliations"]) == 0:
        print("Catalog build failed: zero accepted companies or affiliations.", file=sys.stderr)
        return 1

    if args.check_only:
        return 0

    release_id = write_manifest(args.seed_dir, accepted, rejections)
    build_sqlite_catalog(accepted, settings.catalog_db_path)
    print(f"Built SQLite catalog at {settings.catalog_db_path} (release={release_id}).")

    if args.build_vectors:
        ok = build_vectors(accepted, release_id, settings)
        if ok:
            print(f"Precomputed FastEmbed vectors at {settings.vectors_path}.")
        else:
            print("Warning: vector build skipped; runtime will operate in lexical fallback mode.")

    if args.export_static:
        export_static_snapshot(settings, args.export_static)
        print(f"Exported sanitized static replay snapshot to {args.export_static}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
