"""Light loader for committed aggregates (no numpy/statsmodels): what the deployed app imports."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results"
SYNTH_DIR = ROOT / "results_synthetic"


def load(prefer_real: bool = True) -> tuple[dict, bool]:
    """(results, is_real). Real only if results/aggregates.json exists and is not flagged synthetic."""
    real = RESULTS_DIR / "aggregates.json"
    if prefer_real and real.exists():
        r = json.loads(real.read_text())
        if not r.get("synthetic"):
            return r, True
    return json.loads((SYNTH_DIR / "aggregates.json").read_text()), False
