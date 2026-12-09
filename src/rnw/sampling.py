"""Prereg v1.2 A4: deterministic, outcome-blind subsample of the on-chain graduate list for the CoinGecko screen.
A mint is kept iff u(mint) < p, with u = first 64 bits of sha256(SALT + mint) / 2^64 and p = min(1, TARGET / N).
Pools are screened in increasing u, so if the budget binds early, the screened set is still a uniform sample."""
from __future__ import annotations

import hashlib

import pandas as pd

SALT = "rnw-prereg-v1.2:"
TARGET = 100_000          # sampled graduates
SCREEN_CAP = 105_000      # daily-OHLCV screen calls (pools), hard stop for the screen pass


def u(mint: str) -> float:
    return int.from_bytes(hashlib.sha256((SALT + mint).encode()).digest()[:8], "big") / 2.0 ** 64


def subsample(pools: pd.DataFrame, target: int = TARGET) -> tuple[pd.DataFrame, dict]:
    n = len(pools)
    p = min(1.0, target / n) if n else 1.0
    uu = pools.base_mint.map(u)
    out = pools.assign(sample_u=uu)[uu < p].sort_values("sample_u").reset_index(drop=True)
    return out, {"n_graduates": int(n), "p": p, "n_sampled": int(len(out)), "salt": SALT, "target": target}
