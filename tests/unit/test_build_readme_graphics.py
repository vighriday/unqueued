"""The README graphics script reads the manifest's pre-engine baseline defensively."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

import pytest
from backend.config import ROOT_DIR

SCRIPT = ROOT_DIR / "scripts" / "build_readme_graphics.py"


@pytest.mark.parametrize("baseline", ["absent", None, {"found": 3}])
def test_baseline_found_falls_back_to_two_when_absent_or_null(
    baseline: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = json.loads((ROOT_DIR / "data" / "seed" / "catalog_manifest.json").read_text("utf-8"))
    engine = manifest["email_engine_summary"]
    engine.pop("baseline", None)
    if baseline != "absent":
        engine["baseline"] = baseline
    real_read = Path.read_text
    monkeypatch.setattr(
        Path,
        "read_text",
        lambda self, *a, **k: (
            json.dumps(manifest)
            if self.name == "catalog_manifest.json"
            else real_read(self, *a, **k)
        ),
    )
    monkeypatch.setattr(Path, "write_text", lambda self, *a, **k: 0)  # no graphics written
    monkeypatch.setattr(Path, "mkdir", lambda self, *a, **k: None)
    ns = runpy.run_path(str(SCRIPT))
    expected = baseline["found"] if isinstance(baseline, dict) else 2
    assert ns["BEFORE_FOUND"] == expected
