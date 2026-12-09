"""Prereg v1.3: when the screen/blinded count starts and which cohort it uses.
Start = max(10 Dec 00:01 UTC, moment all 92 on-chain day files exist with parser == "v1.2"), but no later than
10 Dec 12:00 UTC; only if the on-chain list is still incomplete at 12:00 UTC does it start on the v1 union."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

EARLIEST = datetime(2026, 12, 10, 0, 1, tzinfo=timezone.utc)   # 40-day rule: earliest start only
DEADLINE = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)  # latest start
PARSER = "v1.2"
DAYS = pd.date_range("2026-08-01", "2026-11-01", freq="D", inclusive="left")


def missing_days(directory: Path) -> list[str]:
    out = []
    for d in DAYS:
        f, fj = directory / f"{d:%Y-%m-%d}.parquet", directory / f"{d:%Y-%m-%d}.json"
        try:
            ok = f.exists() and fj.exists() and json.loads(fj.read_text()).get("parser") == PARSER
        except (ValueError, OSError):
            ok = False
        if not ok:
            out.append(f"{d:%Y-%m-%d}")
    return out


def decide(now: datetime, onchain_complete: bool) -> str:
    """'wait' | 'onchain' | 'union'."""
    if now < EARLIEST:
        return "wait"
    if onchain_complete:
        return "onchain"
    return "union" if now >= DEADLINE else "wait"
