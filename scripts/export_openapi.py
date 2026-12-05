"""Export the live FastAPI OpenAPI document to docs/api/openapi.json (or verify it is current)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.api import create_app  # noqa: E402
from backend.config import ROOT_DIR, Settings  # noqa: E402

DEFAULT_OUTPUT = ROOT_DIR / "docs" / "api" / "openapi.json"


def render_openapi() -> str:
    """Render the OpenAPI schema deterministically (lexical mode avoids loading the model)."""
    settings = Settings(rank_mode="lexical")
    schema = create_app(settings).openapi()
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--check", action="store_true", help="Exit non-zero if the exported file is stale."
    )
    args = parser.parse_args(argv)

    rendered = render_openapi()
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.exists() else ""
        if current != rendered:
            print(f"{args.output} is stale; run: python scripts/export_openapi.py", file=sys.stderr)
            return 1
        print(f"{args.output} is up to date.")
        return 0

    args.output.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
