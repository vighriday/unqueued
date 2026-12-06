"""Unified single-command local and Render runner for Unqueued."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import ROOT_DIR, Settings  # noqa: E402


def _ensure_catalog(settings: Settings) -> None:
    seed_csvs = list((ROOT_DIR / "data" / "seed").glob("*.csv"))
    if not seed_csvs:
        return
    latest_csv_mtime = max(p.stat().st_mtime for p in seed_csvs)
    needs_build = (
        not settings.catalog_db_path.exists()
        or settings.catalog_db_path.stat().st_mtime < latest_csv_mtime
    )
    if needs_build:
        print("Building catalog database and vectors...")
        res = subprocess.run(
            [sys.executable, str(ROOT_DIR / "scripts" / "import_catalog.py"), "--build-vectors"],
            cwd=ROOT_DIR,
            check=False,
        )
        if res.returncode != 0:
            raise SystemExit(res.returncode)


def _ensure_frontend_build(no_build: bool) -> None:
    if no_build:
        return
    fe_dir = ROOT_DIR / "frontend"
    pkg = fe_dir / "package.json"
    if not pkg.exists():
        return
    npm_exe = shutil.which("npm")
    if not npm_exe:
        print("npm not found on PATH; skipping frontend build.")
        return
    dist_index = fe_dir / "dist" / "index.html"
    src_files = list((fe_dir / "src").rglob("*")) if (fe_dir / "src").exists() else []
    latest_src = max((p.stat().st_mtime for p in src_files if p.is_file()), default=0.0)
    if not dist_index.exists() or dist_index.stat().st_mtime < latest_src:
        if not (fe_dir / "node_modules").exists():
            subprocess.run([npm_exe, "ci"], cwd=fe_dir, check=True)
        subprocess.run([npm_exe, "run", "build"], cwd=fe_dir, check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start Unqueued web service.")
    parser.add_argument("--no-build", action="store_true", help="Skip frontend build step.")
    parser.add_argument(
        "--lexical", action="store_true", help="Force lexical fallback ranking mode."
    )
    args = parser.parse_args(argv)

    if args.lexical:
        os.environ["UNQUEUED_RANK_MODE"] = "lexical"

    settings = Settings.from_env()
    _ensure_catalog(settings)
    _ensure_frontend_build(args.no_build)

    print(f"Starting unqueued. on http://{settings.host}:{settings.port} (workers=1)")
    uvicorn.run(
        "backend.api:app",
        host=settings.host,
        port=settings.port,
        workers=1,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
