"""Prereg §9 robustness runs, §5.6 roundness tiers, §5.7 density test, named supply checks and the descriptive
level scan (prereg v1.4). Input: the fine-pulled token table (one row per token, peak_record columns).
Every entry is {"W", "ci", "n_min_side", ...} or {"error"} / {"not_run"}; nothing here sets a verdict."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import estimator as est

NOMINAL_SUPPLY = 1e9
DENSITY_BIN, DENSITY_H = 0.05, 0.30          # §5.7 density test: McCrary (2008) with fixed bin and bandwidth
SCAN_STEP, SCAN_TOP = 0.05, 12_000_000.0


def _col(df, c, default=np.nan):
    return df[c] if c in df.columns else pd.Series(default, index=df.index)


def _flag(df, c):
    return _col(df, c, False).fillna(False).astype(bool)


def eligible_mask(df, mcap_col="primary_mcap_usd", sol_col="primary_solusd", settled_col="settled_14"):
    m = _col(df, mcap_col)
    return m.notna() & (m > 0) & _flag(df, settled_col) & (m / _col(df, sol_col) >= est.GRAD_FLOOR_SOL)


def _run(x, clusters, T, B, seed, spec=est.Spec()):
    from .results import threshold_result          # late import (results imports this module)
    x, clusters = np.asarray(x, float), np.asarray(clusters)
    ok = np.isfinite(x)
    try:
        r, _ = threshold_result(x[ok], clusters[ok], T, B, seed, spec)
        return {k: r[k] for k in ("W", "ci", "n_min_side", "p", "se_logW", "z", "n_below", "n_above")} | {"T": T}
    except Exception as e:                           # infeasible spec, too few bins, non-finite fit, ...
        return {"T": T, "error": str(e)[:160]}


def mccrary(x, c, b=DENSITY_BIN, h=DENSITY_H):
    """McCrary (2008) density discontinuity at c. Returns W = f(c-)/f(c+) (> 1 = bunching below), 95% CI,
    theta = ln f(c+) - ln f(c-), its SE and the token counts within h on each side."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    k = int(round(h / b))
    edges = c + b * np.arange(-k, k + 1)
    cnt, _ = np.histogram(x, bins=edges)
    mid = 0.5 * (edges[:-1] + edges[1:])
    y = cnt / (n * b)
    est_side = {}
    for side, sel in (("left", mid < c), ("right", mid > c)):
        r, yy = mid[sel] - c, y[sel]
        w = np.clip(1 - np.abs(r) / h, 0, None)
        X = np.column_stack([np.ones_like(r), r])
        beta = np.linalg.lstsq(X * np.sqrt(w)[:, None], yy * np.sqrt(w), rcond=None)[0]
        est_side[side] = float(beta[0])
    fl, fr = est_side["left"], est_side["right"]
    if fl <= 0 or fr <= 0:
        return {"error": "non-positive density estimate", "n_min_side": int(min(cnt[:k].sum(), cnt[k:].sum()))}
    theta = np.log(fr) - np.log(fl)
    se = float(np.sqrt((1.0 / (n * h)) * (24.0 / 5.0) * (1.0 / fr + 1.0 / fl)))
    return {"W": float(np.exp(-theta)), "ci": [float(np.exp(-theta - 1.96 * se)), float(np.exp(-theta + 1.96 * se))],
            "n_min_side": int(min(cnt[:k].sum(), cnt[k:].sum())), "theta": float(theta), "se_theta": se,
            "z": float(theta / se), "method": f"McCrary (2008), bin {b}, bandwidth {h}, local linear, triangular kernel"}


def robustness(fp: pd.DataFrame, B: int, seed: int = est.SEED) -> dict:
    """All §9 runs + named supply checks + §5.7 density test, each at $1M."""
    T = est.PRIMARY_T
    base = eligible_mask(fp)
    x = np.log(_col(fp, "primary_mcap_usd").astype(float))
    cl = _col(fp, "creation_day", 0).to_numpy()
    sol = _col(fp, "primary_solusd").astype(float)
    R = {}

    def add(name, mask, xx=x, spec=est.Spec()):
        mask = np.asarray(mask, bool)
        R[name] = _run(np.asarray(xx)[mask], cl[mask], T, B, seed, spec) | {"n_tokens": int(mask.sum())}

    # peak definition (§9): eligibility re-evaluated with the alternative peak
    for name, mc, sc in (("peak_hourly_high", "hh_mcap_usd", "hh_solusd"), ("peak_hourly_close", "hc_mcap_usd", "hc_solusd")):
        if mc in fp.columns:
            add(name, eligible_mask(fp, mc, sc), np.log(fp[mc].astype(float)))
        else:
            R[name] = {"not_run": f"column {mc} absent"}
    for q in (7, 30):
        add(f"settled_{q}d", eligible_mask(fp, settled_col=f"settled_{q}"))
    for half in (0.45, 0.8):
        add(f"fit_window_pm{half}", base, spec=est.Spec(half=half))
    for bw in (0.025, 0.10):
        add(f"bin_width_{bw}", base, spec=est.Spec(bw=bw))
    for ex in ((-0.10, 0.10), (-0.20, 0.15)):
        add(f"excluded_window_{ex[0]:+.2f}_{ex[1]:+.2f}", base, spec=est.Spec(excl=ex))
    for order in (2, 4):
        add(f"poly_order_{order}", base, spec=est.Spec(order=order))
    add("drop_supply_flagged", base & ~_flag(fp, "supply_flag"))
    # fee-band dummies: the 9,820 SOL tier mapped to USD over SOL's p05-p95 at peak times (eligible tokens)
    s = sol[base]
    if len(s):
        band = (float(np.log(9_820 * np.nanquantile(s, 0.05))), float(np.log(9_820 * np.nanquantile(s, 0.95))))
        spec_fb = est.Spec(extra_dummy_intervals=(band,))
        lnT = np.log(T)
        edges = est.bin_edges(lnT, spec_fb.half, spec_fb.bw)
        _, dum = est._design(edges, lnT, spec_fb)
        mid = 0.5 * (edges[:-1] + edges[1:])
        n_left, n_right = int((~dum & (mid < lnT)).sum()), int((~dum & (mid > lnT)).sum())
        if min(n_left, n_right) >= 3:
            add("fee_band_dummies", base, spec=spec_fb)
        else:   # the counterfactual would be a one-sided extrapolation
            R["fee_band_dummies"] = {"error": f"not estimable: {n_left} un-dummied bins below and {n_right} above $1M "
                                              f"(need >= 3 each side)"}
        R["fee_band_dummies"] |= {"band_usd": [float(np.exp(band[0])), float(np.exp(band[1]))],
                                  "undummied_bins_below_above": [n_left, n_right]}
    mf, tr = _flag(fp, "found_by_megafilter"), _flag(fp, "found_by_trades")
    add("megafilter_found_only", base & mf)
    add("trades_only", base & tr & ~mf)
    lo_b, hi_b = est.STRICT_SOL_BOUNDS
    add("strict_clean_subsample", base & ((sol < lo_b) | (sol > hi_b)))
    month = pd.to_datetime(_col(fp, "pool_created_at", 0), unit="s", utc=True).dt.strftime("%Y-%m")
    for m in sorted(month[base].unique()):
        add(f"month_{m}", base & (month == m))
    R["secondary_dex_cohort"] = {"not_run": "secondary DEX cohort not run (prereg §1: optional, budget)"}
    # named checks (v1.4)
    if "primary_price" in fp.columns:
        xn = np.log(fp.primary_price.astype(float) * NOMINAL_SUPPLY)
        nominal_ok = xn.notna() & _flag(fp, "settled_14") & (np.exp(xn) / sol >= est.GRAD_FLOOR_SOL)
        add("check_nominal_1B_supply", nominal_ok, xn)
    add("check_drop_capped", base & ~_flag(fp, "capped"))
    # §5.7 density test at ln $1M
    R["density_test_mccrary"] = mccrary(x[base], np.log(T))
    return R


def tiers(level_results: dict[float, dict], placebo_results: list[dict]) -> dict:
    """§5.6: inverse-variance pooled ln W by roundness tier (descriptive)."""
    def tier(T):
        m = T / 10 ** np.floor(np.log10(T) + 1e-9)
        return "10^k" if abs(m - 1) < 1e-6 else "5x10^k" if abs(m - 5) < 1e-6 else "other_round"
    groups: dict[str, list[dict]] = {"10^k": [], "5x10^k": [], "other_round": [], "not_round": []}
    for T, r in level_results.items():
        groups[tier(T)].append(r)
    groups["not_round"] = [r for r in placebo_results if r.get("counted")]
    out = {}
    for g, rs in groups.items():
        rs = [r for r in rs if r.get("W") and r.get("se_logW") and np.isfinite(r["se_logW"]) and r["se_logW"] > 0]
        if not rs:
            out[g] = {"error": "no estimable levels"}
            continue
        w = np.array([1 / r["se_logW"] ** 2 for r in rs])
        lw = np.array([np.log(r["W"]) for r in rs])
        m, se = float((w * lw).sum() / w.sum()), float(np.sqrt(1 / w.sum()))
        out[g] = {"W": float(np.exp(m)), "ci": [float(np.exp(m - 1.96 * se)), float(np.exp(m + 1.96 * se))],
                  "n_min_side": int(min(r["n_min_side"] for r in rs)), "levels": [float(r["T"]) for r in rs],
                  "method": "inverse-variance pooled ln W"}
    return out


def level_scan(x, clusters, floor_usd: float, B: int, seed: int = est.SEED, half: float = 0.6) -> dict:
    """Descriptive: W and CI at every 0.05 ln step (grid anchored at $1M) plus every round level, from the
    first level whose fit window lies above the data floor up to $12M. No verdict attaches to it."""
    lo, hi = np.log(floor_usd) + half, np.log(SCAN_TOP)
    k0, k1 = int(np.ceil((lo - np.log(1e6)) / SCAN_STEP - 1e-9)), int(np.floor((hi - np.log(1e6)) / SCAN_STEP + 1e-9))
    grid = {round(float(np.exp(np.log(1e6) + k * SCAN_STEP)), 2) for k in range(k0, k1 + 1)}
    grid |= {float(R) for R in est.ROUND_LEVELS if lo - 1e-9 <= np.log(R) <= hi + 1e-9}
    pts = []
    for T in sorted(grid):
        r = _run(x, clusters, T, B, seed)
        r["round"] = any(abs(np.log(T / R)) < 1e-6 for R in est.ROUND_LEVELS)
        pts.append(r)
    return {"descriptive": True, "note": "Descriptive level scan; no verdict attaches to it (prereg v1.4).",
            "step": SCAN_STEP, "floor_usd": floor_usd, "B": B, "points": pts}
