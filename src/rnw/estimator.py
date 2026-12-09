"""Bunching estimator for round-number walls (prereg §5–§6). Network-free.

x = ln(peak market cap). Bins of width `bw` aligned so ln T is an edge, fit window ln T +/- half.
Counterfactual: Poisson GLM of bin counts on a polynomial in the (scaled) bin midpoint plus one
dummy per dummied bin (own excluded window + other levels' windows). cf = polynomial part only.
Headline: normalised wall ratio W = [obs_below/obs_above] / [cf_below/cf_above], 0.10 per side.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import statsmodels.api as sm

EPS = 1e-9
ROUND_MULTS = (1.0, 2.0, 2.5, 3.0, 5.0)
ROUND_LEVELS = tuple(m * 10.0**k for k in range(4, 8) for m in ROUND_MULTS)  # $10k .. $50M
HEADLINE_SIDE = 0.10
PRIMARY_T = 1_000_000.0
FAMILY_T = (500_000.0, 5_000_000.0, 10_000_000.0)   # Holm family (R3: $100k dropped)
SOL_SECONDARY_T = 10_000.0      # SOL-space key secondary (prereg §7)
SOL_FEE_TEST_T = 14_740.0       # PumpSwap fee tier clear of round SOL levels (prereg §4.3)
CLEAN_SOL_BOUNDS = (90.5, 110.5)  # R3 clean subsample: SOLUSD at peak hour < 90.5 or > 110.5 (headline)
STRICT_SOL_BOUNDS = (81.87, 122.14)  # 100*e^-0.2, 100*e^0.2: SOL wall's +/-0.10 spread clear of $1M's window
FINE_SCREEN_USD = 250_000.0
GRAD_FLOOR_SOL = 620.0
SEED = 20261209


@dataclass
class Spec:
    half: float = 0.6
    bw: float = 0.05
    excl: tuple[float, float] = (-0.15, 0.10)
    order: int = 3
    side: float = HEADLINE_SIDE
    other_levels: tuple[float, ...] = ROUND_LEVELS          # USD levels whose windows get dummied
    extra_dummy_intervals: tuple[tuple[float, float], ...] = ()  # absolute ln-USD intervals (e.g. fee bands)


@dataclass
class Fit:
    lnT: float
    edges: np.ndarray
    obs: np.ndarray
    cf: np.ndarray
    dummied: np.ndarray
    own: np.ndarray
    W: float
    raw_ratio: float
    b: float
    m: float
    b_norm: float
    n_below: int
    n_above: int
    extra: dict = field(default_factory=dict)


def _is_multiple(a: float, b: float) -> bool:
    k = a / b
    return abs(k - round(k)) < 1e-6


def check_spec(spec: "Spec") -> None:
    """R3 Q7 #6: window, side and excluded-window edges must be whole multiples of the bin width."""
    for name, v in (("half", spec.half), ("side", spec.side)):
        if not _is_multiple(v, spec.bw):
            raise ValueError(f"{name}={v} is not a multiple of bin width {spec.bw}")


def bin_edges(lnT: float, half: float, bw: float) -> np.ndarray:
    if not _is_multiple(half, bw):
        raise ValueError(f"fit half-width {half} is not a multiple of bin width {bw}")
    n = int(round(half / bw))
    return lnT + bw * np.arange(-n, n + 1)


def _overlaps(lo, hi, a, b):
    return (lo < b - EPS) & (hi > a + EPS)


def _design(edges, lnT, spec: Spec, with_other=True):
    lo, hi = edges[:-1], edges[1:]
    own = _overlaps(lo, hi, lnT + spec.excl[0], lnT + spec.excl[1])
    dummied = own.copy()
    if with_other:
        for R in spec.other_levels:
            lnR = np.log(R)
            if abs(lnR - lnT) < EPS:
                continue
            dummied |= _overlaps(lo, hi, lnR + spec.excl[0], lnR + spec.excl[1])
        for a, b in spec.extra_dummy_intervals:
            dummied |= _overlaps(lo, hi, a, b)
    return own, dummied


def _poly(mid, lnT, half, order):
    z = (mid - lnT) / half
    return np.column_stack([z**p for p in range(order + 1)])


def fit_counts(obs: np.ndarray, edges: np.ndarray, lnT: float, spec: Spec,
               own: np.ndarray | None = None, dummied: np.ndarray | None = None) -> Fit:
    if own is None or dummied is None:
        own, dummied = _design(edges, lnT, spec)
    check_spec(spec)
    mid = 0.5 * (edges[:-1] + edges[1:])
    P = _poly(mid, lnT, spec.half, spec.order)
    keep = ~dummied
    if keep.sum() <= spec.order + 1:
        raise ValueError("too few non-dummied bins for polynomial order")
    # Fit on non-dummied bins only (equivalent to one dummy per dummied bin, but zero counts are harmless).
    res = sm.GLM(obs[keep], P[keep], family=sm.families.Poisson()).fit(method="newton", maxiter=200)
    beta = np.asarray(res.params)
    if not np.all(np.isfinite(beta)):
        raise FloatingPointError("non-finite Poisson coefficients")
    cf = np.exp(P @ beta)
    return _summarise(obs, cf, edges, lnT, spec, own, dummied)


def _summarise(obs, cf, edges, lnT, spec, own, dummied, extra=None) -> Fit:
    lo, hi = edges[:-1], edges[1:]
    below = (lo >= lnT - spec.side - EPS) & (hi <= lnT + EPS)
    above = (lo >= lnT - EPS) & (hi <= lnT + spec.side + EPS)
    ob, oa = obs[below].sum(), obs[above].sum()
    cb, ca = cf[below].sum(), cf[above].sum()
    raw = ob / oa if oa > 0 else np.inf
    W = raw / (cb / ca) if oa > 0 else np.inf
    own_below = own & (hi <= lnT + EPS)
    own_above = own & (lo >= lnT - EPS)
    b = float((obs - cf)[own_below].sum())
    m = float((cf - obs)[own_above].sum())
    return Fit(lnT, edges, obs, cf, dummied, own, float(W), float(raw), b, m,
               b / float(cf[own_below].sum()), int(ob), int(oa), extra or {})


def fit_threshold(x: np.ndarray, T: float, spec: Spec = Spec()) -> Fit:
    lnT = float(np.log(T))
    edges = bin_edges(lnT, spec.half, spec.bw)
    obs, _ = np.histogram(x, bins=edges)
    return fit_counts(obs.astype(float), edges, lnT, spec)


def fit_pooled(x_by_T: dict[float, np.ndarray], spec: Spec = Spec()) -> Fit:
    """Stacked estimator (prereg §6.2 fallback): rows = (threshold, bin); each threshold has its own
    polynomial, fitted on its non-dummied bins (own window + other levels' windows left out).
    W pooled from summed obs and summed cf in the headline windows on distance d = x - ln T.
    NOTE: fit windows of neighbouring thresholds overlap (e.g. $500k and $1M share $549k-$911k), so a token can
    enter two rows. Inference must come from a token-level bootstrap that recomputes this statistic."""
    check_spec(spec)
    Ts = sorted(x_by_T)
    edges0 = bin_edges(0.0, spec.half, spec.bw)
    nb = len(edges0) - 1
    mid0 = 0.5 * (edges0[:-1] + edges0[1:])
    own0, _ = _design(edges0, 0.0, spec, with_other=False)
    blocks_X, obs_all, keep_all = [], [], []
    for j, T in enumerate(Ts):
        lnT = float(np.log(T))
        edges = edges0 + lnT
        obs, _ = np.histogram(x_by_T[T], bins=edges)
        _, dum = _design(edges, lnT, spec)
        keep_all.append(~dum)
        obs_all.append(obs.astype(float))
        P = _poly(mid0 + lnT, lnT, spec.half, spec.order)
        Pblock = np.zeros((nb, len(Ts) * P.shape[1]))
        Pblock[:, j * P.shape[1]:(j + 1) * P.shape[1]] = P
        blocks_X.append(Pblock)
    obs = np.concatenate(obs_all)
    Xp = np.vstack(blocks_X)
    keep = np.concatenate(keep_all)
    res = sm.GLM(obs[keep], Xp[keep], family=sm.families.Poisson()).fit(method="newton", maxiter=200)
    beta = np.asarray(res.params)
    if not np.all(np.isfinite(beta)):
        raise FloatingPointError("non-finite Poisson coefficients")
    cf = np.exp(Xp @ beta)
    obs_d = obs.reshape(len(Ts), nb).sum(0)
    cf_d = cf.reshape(len(Ts), nb).sum(0)
    return _summarise(obs_d, cf_d, edges0, 0.0, spec, own0, own0, extra={"thresholds": Ts})


def cluster_bootstrap(stat_fn, n_tokens: int, clusters: np.ndarray, B: int = 2000, seed: int = SEED):
    """Resample clusters (creation days) with replacement; stat_fn(idx) -> float. Returns draws."""
    rng = np.random.default_rng(seed)
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    members = [np.flatnonzero(inv == k) for k in range(len(uniq))]
    out = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(uniq), len(uniq))
        idx = np.concatenate([members[k] for k in pick])
        try:
            out[b] = stat_fn(idx)
        except Exception:
            out[b] = np.nan
    return out


MAX_FAILED_SHARE = 0.01


class BootstrapFailure(RuntimeError):
    pass


def draw_failures(draws: np.ndarray) -> dict:
    bad_nan = int(np.isnan(draws).sum())
    bad_inf = int((~np.isnan(draws) & (~np.isfinite(draws) | (draws <= 0))).sum())
    return {"n": len(draws), "failed": bad_nan, "infinite_or_zero": bad_inf,
            "share_bad": (bad_nan + bad_inf) / len(draws)}


def ci_and_p(est: float, draws: np.ndarray, level: float = 0.95, max_failed: float = MAX_FAILED_SHARE):
    """Percentile CI on W and two-sided p for log W = 0. Failed (NaN) and infinite/zero draws are counted;
    raises BootstrapFailure if they exceed `max_failed` of all draws (R3 Q7 #2)."""
    f = draw_failures(draws)
    if f["share_bad"] > max_failed:
        raise BootstrapFailure(f"{f['share_bad']:.1%} of bootstrap draws failed or were infinite: {f}")
    d = np.log(draws[np.isfinite(draws) & (draws > 0)])
    a = (1 - level) / 2
    lo, hi = np.exp(np.quantile(d, [a, 1 - a]))
    p = 2 * min((d <= 0).mean(), (d >= 0).mean())
    return float(lo), float(hi), float(max(p, 1 / len(draws)))


def wall_ratio_ci(x: np.ndarray, clusters: np.ndarray, T: float, spec: Spec = Spec(),
                  B: int = 2000, seed: int = SEED):
    x = np.asarray(x)
    fit = fit_threshold(x, T, spec)
    draws = cluster_bootstrap(lambda idx: fit_threshold(x[idx], T, spec).W, len(x), clusters, B, seed)
    lo, hi, p = ci_and_p(fit.W, draws)
    fit.extra["bootstrap"] = draw_failures(draws)
    fit.extra["se_logW"] = float(np.nanstd(np.log(draws[np.isfinite(draws) & (draws > 0)]), ddof=1))
    fit.extra["z"] = float(np.log(fit.W) / fit.extra["se_logW"]) if fit.W > 0 and np.isfinite(fit.W) else np.nan
    return fit, (lo, hi), p, draws


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def verdict(W: float, ci: tuple[float, float], n_per_side_min: int, z_rank_from_top: int | None) -> str:
    """Prereg §6.2 (R3 Q3 order); first matching row wins.
    z_rank_from_top: rank of $1M's z = ln W / SE among itself + counted placebos (1 = above all)."""
    lo, hi = ci
    if W >= 1.3 and lo > 1.1 and z_rank_from_top is not None and z_rank_from_top <= 2:
        return "Wall"
    if lo >= 0.9 and hi <= 1.15 and n_per_side_min >= 300:
        return "No meaningful wall (Myth)"
    if lo > 1.0:
        return "Weak wall"
    if hi < 1.0:
        return "Reverse"
    return "Not enough tokens to tell"


def clean_subsample_verdict(verdict_r3: str, verdict_strict: str) -> str:
    """Amendment v1.1 A1: the R3 bounds decide, but 'Reverse' on the clean subsample stands only if it also
    holds under the strict bounds; otherwise 'not separable'."""
    if verdict_r3 == "Reverse" and verdict_strict != "Reverse":
        return "not separable"
    return verdict_r3


def placebo_grid(lo: float = 80_000.0, hi: float = 12_000_000.0, step: float = 0.05,
                 skip_below: float = 0.25, skip_above: float = 0.20, round_levels=ROUND_LEVELS,
                 data_floor_usd: float | None = None, half: float = 0.6):
    """Pseudo-thresholds every `step` log units in [lo, hi] (prereg §5.5, R3 Q2).
    Skip p if ln p lies in (ln R - skip_below, ln R + skip_above) for any round level R. Asymmetric because R's
    excluded window is [-0.15, +0.10): with a +/-0.10 headline window a placebo must sit >= 0.25 below R and
    >= 0.20 above R for R's bunching mass to stay out of it. Also drop p if its fit window (ln p - half)
    starts below the data floor (max of the 620 SOL drop at SOL's maximum and the $250k fine-pull screen)."""
    pts = np.log(lo) + step * np.arange(int(np.floor((np.log(hi) - np.log(lo)) / step + EPS)) + 1)
    lv = np.log(np.asarray(round_levels, dtype=float))
    d = pts[:, None] - lv[None, :]
    keep = ~np.any((d > -skip_below + EPS) & (d < skip_above - EPS), axis=1)
    if data_floor_usd is not None:
        keep &= pts - half >= np.log(data_floor_usd) - EPS
    return np.exp(pts[keep])


def wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return (np.nan, np.nan, np.nan)
    p = k / n
    den = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return p, c - h, c + h


def pass_through_cf(fit: "Fit", x: np.ndarray, side: float = HEADLINE_SIDE):
    """Observed vs counterfactual-implied pass-through at T (R3 Q7 #8), with the lower level T*e^-side
    (= 0.905T, aligned to bin edges). Counts above the excluded window are observed (unaffected by a wall);
    counts inside [T e^-side, T e^excl_hi) use the fitted counterfactual."""
    x = np.asarray(x)
    lnT = fit.lnT
    lo_e, hi_e = fit.edges[:-1], fit.edges[1:]
    own_hi = hi_e[fit.own].max()
    n_far = int((x >= own_hi).sum())
    in_lo = (lo_e >= lnT - side - EPS) & (hi_e <= own_hi + EPS)
    in_hi = (lo_e >= lnT - EPS) & (hi_e <= own_hi + EPS)
    obs_rate = (int((x >= lnT).sum())) / max(1, int((x >= lnT - side).sum()))
    cf_rate = (n_far + fit.cf[in_hi].sum()) / (n_far + fit.cf[in_lo].sum())
    return {"observed": obs_rate, "counterfactual": float(cf_rate)}


def pass_through_prereg(x: np.ndarray, T: float, side: float = HEADLINE_SIDE):
    """Prereg §5.7: among tokens whose peak reached >= T*e^-side (~0.905T), share that reached >= T. Wilson CI."""
    x = np.asarray(x)
    reach = x >= np.log(T) - side
    n = int(reach.sum()); k = int((x[reach] >= np.log(T)).sum())
    rate, lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": rate, "lo": lo, "hi": hi}


def pass_through(x: np.ndarray, T: float):
    """Among tokens whose peak reached >= 0.9T, share that reached >= T, with Wilson CI."""
    x = np.asarray(x)
    reach = x >= np.log(0.9 * T)
    k = int((x[reach] >= np.log(T)).sum())
    return (k, int(reach.sum())) + tuple(wilson(k, int(reach.sum())))
