"""SYNTHETIC token tables (peak_record columns) for building and testing; never real data."""
from __future__ import annotations

import numpy as np
import pandas as pd

AUG1 = 1785542400   # 2026-08-01 00:00 UTC


def tokens(q: float = 0.3, n: int = 60_000, seed: int = 1, supply_dev: float = 0.0) -> pd.DataFrame:
    """q > 0: move that share of just-above-$1M peaks to just below (a wall); q < 0: the reverse."""
    rng = np.random.default_rng(seed)
    x = np.log(250_000) + rng.exponential(1.0, n)
    lnT = np.log(1e6)
    if q > 0:
        above = np.flatnonzero((x >= lnT) & (x < lnT + 0.10))
        mv = above[rng.random(len(above)) < q]
        x[mv] = lnT - 0.10 * rng.random(len(mv))
    elif q < 0:
        below = np.flatnonzero((x >= lnT - 0.10) & (x < lnT))
        mv = below[rng.random(len(below)) < -q]
        x[mv] = lnT + 0.10 * rng.random(len(mv))
    supply = np.full(n, 1e9)
    flag = rng.random(n) < 0.05
    supply[flag] *= 1 + supply_dev
    mcap = np.exp(x)
    sol = rng.uniform(71, 124.4, n)          # Aug-Oct 2026 hourly SOLUSD range (CoinGecko)
    created = AUG1 + rng.integers(0, 92 * 86400, n)
    hh = mcap * np.exp(rng.uniform(0, 0.03, n))
    hc = mcap * np.exp(-rng.uniform(0, 0.03, n))
    return pd.DataFrame({
        "pool_created_at": created, "creation_day": created // 86400,
        "primary_price": mcap / supply, "supply": supply, "supply_flag": flag,
        "primary_mcap_usd": mcap, "primary_solusd": sol, "hh_mcap_usd": hh, "hh_solusd": sol,
        "hc_mcap_usd": hc, "hc_solusd": sol, "capped": rng.random(n) < 0.02,
        "settled_7": rng.random(n) < 0.97, "settled_14": rng.random(n) < 0.98, "settled_30": rng.random(n) < 0.99,
        "found_by_trades": rng.random(n) < 0.5, "found_by_megafilter": rng.random(n) < 0.1, "fine_pulled": True})
