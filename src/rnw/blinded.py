"""Blinded counts (prereg §8). Outputs ONLY counts in symmetric windows: never a below/above split, ratio or
histogram. Every function here is checked by tests to emit no split keys."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .estimator import CLEAN_SOL_BOUNDS, GRAD_FLOOR_SOL, PRIMARY_T, STRICT_SOL_BOUNDS

USD_T = {"$500k": 500_000.0, "$1M": 1_000_000.0, "$5M": 5_000_000.0, "$10M": 10_000_000.0}
SOL_T = {"10,000 SOL": 10_000.0, "14,740 SOL": 14_740.0}
FORBIDDEN = ("below", "above", "ratio", "split", "hist")


def eligible(peaks: pd.DataFrame, settled_col: str = "settled_14") -> pd.Series:
    has = peaks.get("primary_mcap_usd", pd.Series(np.nan, index=peaks.index)).notna()
    sol_eq = peaks["primary_mcap_usd"] / peaks["primary_solusd"]
    return has & peaks[settled_col].astype(bool) & (sol_eq >= GRAD_FLOOR_SOL)


def _window_counts(v: pd.Series, T: float) -> dict:
    lv = np.log(v.dropna().values)
    lnT = np.log(T)
    combined = int(((lv >= lnT - 0.10) & (lv < lnT + 0.10)).sum())
    return {"n_in_0.5T_2T": int(((lv >= lnT + np.log(0.5)) & (lv < lnT + np.log(2))).sum()),
            "n_in_lnT_pm_0.10_combined": combined, "projected_per_side_0.45x": round(0.45 * combined, 1)}


def chapman(nA: int, nB: int, nAB: int) -> float:
    return (nA + 1) * (nB + 1) / (nAB + 1) - 1


def two_list(df: pd.DataFrame) -> dict:
    a, b = df.found_by_trades.astype(bool), df.found_by_megafilter.astype(bool)
    nA, nB, nAB, nU = int(a.sum()), int(b.sum()), int((a & b).sum()), int((a | b).sum())
    N = chapman(nA, nB, nAB)
    return {"n_trades": nA, "n_megafilter": nB, "n_both": nAB, "n_union": nU,
            "coverage_trades_list": nAB / nB if nB else np.nan, "coverage_megafilter": nAB / nA if nA else np.nan,
            "chapman_total": round(N, 1), "union_coverage_of_chapman": nU / N if N > 0 else np.nan}


def blinded_counts(peaks: pd.DataFrame) -> dict:
    out = {"n_pools": len(peaks), "n_fine_pulled": int(peaks.fine_pulled.sum()),
           "n_screen_under_250k": int((~peaks.fine_pulled.astype(bool)).sum())}
    fp = peaks[peaks.fine_pulled.astype(bool)].copy()
    out["n_no_qualifying_minute"] = int(fp.primary_mcap_usd.isna().sum()) if len(fp) else 0
    out["n_capped"] = int(fp.capped.fillna(False).astype(bool).sum()) if len(fp) else 0
    out["n_supply_flagged"] = int(fp.supply_flag.fillna(False).astype(bool).sum()) if len(fp) else 0
    if not len(fp):
        return out
    fp["sol_eq"] = fp.primary_mcap_usd / fp.primary_solusd
    out["n_under_620_sol"] = int((fp.sol_eq < GRAD_FLOOR_SOL).sum())
    el = eligible(fp)
    out["n_eligible"] = int(el.sum())
    unsettled = fp.primary_mcap_usd.notna() & ~fp.settled_14.astype(bool)
    thr = {}
    for name, T in USD_T.items():
        thr[name] = _window_counts(fp.loc[el, "primary_mcap_usd"], T)
        thr[name]["n_unsettled_in_0.5T_2T"] = _window_counts(fp.loc[unsettled, "primary_mcap_usd"], T)["n_in_0.5T_2T"]
    for name, T in SOL_T.items():
        thr[name] = _window_counts(fp.loc[el, "sol_eq"], T)
    out["thresholds"] = thr
    # SOL buckets at $1M (R3 Q6) -- tokens in [0.5T, 2T] by SOLUSD at the peak hour
    w = el & (fp.primary_mcap_usd >= 0.5 * PRIMARY_T) & (fp.primary_mcap_usd < 2 * PRIMARY_T)
    s = fp.loc[w, "primary_solusd"]
    for lab, (lo, hi) in (("r3", CLEAN_SOL_BOUNDS), ("strict", STRICT_SOL_BOUNDS)):
        out[f"sol_buckets_{lab}"] = {f"lt_{lo}": int((s < lo).sum()), "middle": int(((s >= lo) & (s <= hi)).sum()),
                                     f"gt_{hi}": int((s > hi).sum())}
    # two-list coverage by SCREENED peak in [0.5T, 2T] at $1M, overall and per creation month
    sw = peaks[(peaks.screen_peak_usd >= 0.5 * PRIMARY_T) & (peaks.screen_peak_usd < 2 * PRIMARY_T)].copy()
    out["two_list_screened_0.5T_2T_at_1M"] = two_list(sw) if len(sw) else {}
    sw["month"] = pd.to_datetime(sw.pool_created_at, unit="s", utc=True).dt.strftime("%Y-%m")
    out["two_list_by_month"] = {m: two_list(g) for m, g in sw.groupby("month")}
    if "in_onchain_list" in peaks.columns:   # Amendment v1.1: coverage of the union against the complete list
        on = sw[sw.in_onchain_list.astype(bool)]
        cov = lambda g: {"n_onchain": len(g), "share_found_by_trades": float(g.found_by_trades.mean()) if len(g) else np.nan,
                         "share_found_by_megafilter": float(g.found_by_megafilter.mean()) if len(g) else np.nan,
                         "share_found_by_union": float((g.found_by_trades | g.found_by_megafilter).mean()) if len(g) else np.nan}
        out["coverage_vs_onchain_screened_0.5T_2T_at_1M"] = cov(on)
        out["coverage_vs_onchain_by_month"] = {m: cov(g) for m, g in on.groupby("month")}
    return out


def assert_blind(obj, path="") -> None:
    """Fail loudly if any key looks like a split/ratio/histogram."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(f in str(k).lower() for f in FORBIDDEN):
                raise AssertionError(f"blinded output contains forbidden key {path}/{k}")
            assert_blind(v, f"{path}/{k}")
