"""Repository hygiene, secret, PII, and scope-leakage guard."""

from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_TRACKED_PREFIXES = (
    "docs/internal/",
    "data/private/",
)

FORBIDDEN_TRACKED_EXACT = {
    ".env",
    "data/catalog.db",
    "data/catalog_vectors.npz",
}

# Patterns that must never appear in public tracked repository files.
FORBIDDEN_TEXT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("openai_like_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("internal_doc_path", re.compile(r"docs[/\\]internal", re.IGNORECASE)),
    ("internal_prd_ref", re.compile(r"Unqueued_(?:Final_)?PRD", re.IGNORECASE)),
    ("internal_version_ref", re.compile(r"\bv2\.1\b|\bv3\.0\b", re.IGNORECASE)),
    (
        "assignment_brief_ref",
        re.compile(r"Tech Internship Assignment Brief|tally\.so/r/", re.IGNORECASE),
    ),
    ("reference_tool_leak", re.compile(r"\bmpped\.com\b", re.IGNORECASE)),
)

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# Files legitimately containing pattern definitions or public maintainer metadata.
ALLOW_PATTERN_DEF_FILES = {
    "scripts/check_repo_hygiene.py",
}

ALLOW_EMAIL_DOMAIN_SUFFIXES = (
    "@example.invalid",
    "@example.com",
    "@users.noreply.github.com",
)


def _list_candidate_files() -> list[Path]:
    """Return tracked files if git is initialized, else walk public tree."""
    git_dir = ROOT / ".git"
    if git_dir.exists():
        res = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        if res.returncode == 0:
            raw = res.stdout.decode("utf-8", errors="replace")
            paths = [ROOT / p for p in raw.split("\0") if p]
            # Also check untracked non-ignored files so pre-commit catches leaks early.
            res_untracked = subprocess.run(
                ["git", "ls-files", "--others", "--exclude-standard", "-z"],
                cwd=ROOT,
                capture_output=True,
                check=False,
            )
            if res_untracked.returncode == 0:
                raw_u = res_untracked.stdout.decode("utf-8", errors="replace")
                paths.extend(ROOT / p for p in raw_u.split("\0") if p)
            return sorted(set(paths))

    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = Path(dirpath).relative_to(ROOT).as_posix()
        dirnames[:] = [
            d
            for d in dirnames
            if d
            not in {
                ".git",
                ".venv",
                "venv",
                "node_modules",
                "__pycache__",
                ".pytest_cache",
                ".ruff_cache",
            }
            and f"{rel_dir}/{d}".lstrip("./") not in {"docs/internal", "data/private"}
        ]
        if rel_dir.startswith(("docs/internal", "data/private")):
            continue
        for fn in filenames:
            files.append(Path(dirpath) / fn)
    return sorted(files)


def _is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def catalog_domains(root: Path) -> set[str]:
    """Canonical domains of catalog companies; empty if the seed file is absent."""
    path = root / "data" / "seed" / "companies.csv"
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as fh:
        return {
            (row.get("canonical_domain") or "").strip().lower() for row in csv.DictReader(fh)
        } - {""}


def run_checks() -> list[str]:
    errors: list[str] = []
    files = _list_candidate_files()
    domains = catalog_domains(ROOT)

    for path in files:
        if not path.exists() or path.is_dir():
            continue
        rel = path.relative_to(ROOT).as_posix()

        if (
            any(rel.startswith(prefix) for prefix in FORBIDDEN_TRACKED_PREFIXES)
            or rel in FORBIDDEN_TRACKED_EXACT
        ):
            errors.append(f"[FORBIDDEN_PATH] Internal or runtime-only path exposed in repo: {rel}")
            continue

        raw = path.read_bytes()
        if _is_binary(raw):
            continue
        text = raw.decode("utf-8", errors="replace")

        if rel not in ALLOW_PATTERN_DEF_FILES:
            for line_no, line in enumerate(text.splitlines(), start=1):
                for label, pattern in FORBIDDEN_TEXT_PATTERNS:
                    if pattern.search(line):
                        errors.append(f"[{label}] {rel}:{line_no}: forbidden reference detected")

        # Founder addresses at catalog companies must never appear, in any tracked file.
        if domains:
            for line_no, line in enumerate(text.splitlines(), start=1):
                for match in EMAIL_REGEX.findall(line):
                    domain = match.rsplit("@", 1)[1].lower()
                    if any(domain == d or domain.endswith("." + d) for d in domains):
                        errors.append(
                            f"[FOUNDER_EMAIL_LEAK] {rel}:{line_no}: catalog-domain email address in tracked file"
                        )

        # Strict email guard on public data seed & example files.
        if rel.startswith("data/seed/") or rel.startswith("data/examples/"):
            for line_no, line in enumerate(text.splitlines(), start=1):
                for match in EMAIL_REGEX.findall(line):
                    if not match.lower().endswith(ALLOW_EMAIL_DOMAIN_SUFFIXES):
                        errors.append(
                            f"[PUBLIC_EMAIL_LEAK] {rel}:{line_no}: email-like string '{match}' forbidden in public seed"
                        )

        # Ensure .env.example never contains real credentials.
        if rel == ".env.example":
            for line_no, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "PASSWORD=" in stripped:
                    errors.append(
                        f"[ENV_SECRET] {rel}:{line_no}: uncommented password line in .env.example"
                    )

    return errors


def main() -> int:
    errors = run_checks()
    if errors:
        print("Repository hygiene check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("Repository hygiene check PASSED (0 leaks, 0 exposed internal paths).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
