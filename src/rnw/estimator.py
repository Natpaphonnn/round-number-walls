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
FAMILY_T = (100_000.0, 500_000.0, 5_000_000.0, 10_000_000.0)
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


def bin_edges(lnT: float, half: float, bw: float) -> np.ndarray:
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
    mid = 0.5 * (edges[:-1] + edges[1:])
    P = _poly(mid, lnT, spec.half, spec.order)
    D = np.eye(len(mid))[:, dummied]
    X = np.hstack([P, D])
    if (~dummied).sum() <= spec.order + 1:
        raise ValueError("too few non-dummied bins for polynomial order")
    res = sm.GLM(obs, X, family=sm.families.Poisson()).fit(method="newton", maxiter=200)
    beta = np.asarray(res.params)[: P.shape[1]]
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
    polynomial and its own other-level dummies; own-window dummies are shared on distance d = x - ln T.
    W pooled from summed obs and summed cf in the headline windows."""
    Ts = sorted(x_by_T)
    edges0 = bin_edges(0.0, spec.half, spec.bw)
    nb = len(edges0) - 1
    mid0 = 0.5 * (edges0[:-1] + edges0[1:])
    own0, _ = _design(edges0, 0.0, spec, with_other=False)
    own_idx = np.flatnonzero(own0)
    blocks_X, obs_all, other_cols = [], [], []
    for j, T in enumerate(Ts):
        lnT = float(np.log(T))
        edges = edges0 + lnT
        obs, _ = np.histogram(x_by_T[T], bins=edges)
        _, dum = _design(edges, lnT, spec)
        other = dum & ~own0
        obs_all.append(obs.astype(float))
        P = _poly(mid0 + lnT, lnT, spec.half, spec.order)
        Pblock = np.zeros((nb, len(Ts) * P.shape[1]))
        Pblock[:, j * P.shape[1]:(j + 1) * P.shape[1]] = P
        blocks_X.append(Pblock)
        other_cols.append(other)
    obs = np.concatenate(obs_all)
    Xp = np.vstack(blocks_X)
    D_own = np.vstack([np.eye(nb)[:, own_idx] for _ in Ts])
    D_other = []
    for j, other in enumerate(other_cols):
        for i in np.flatnonzero(other):
            col = np.zeros(nb * len(Ts)); col[j * nb + i] = 1.0
            D_other.append(col)
    X = np.hstack([Xp, D_own] + ([np.column_stack(D_other)] if D_other else []))
    res = sm.GLM(obs, X, family=sm.families.Poisson()).fit(method="newton", maxiter=200)
    beta = np.asarray(res.params)[: Xp.shape[1]]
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


def ci_and_p(est: float, draws: np.ndarray, level: float = 0.95):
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
    return fit, (lo, hi), p, draws


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def verdict(W: float, ci: tuple[float, float], n_per_side_min: int, rank_from_top: int | None) -> str:
    """Prereg §6.2; first matching row wins. rank_from_top: 1 = $1M above all placebos."""
    lo, hi = ci
    if W >= 1.3 and lo > 1.1 and rank_from_top is not None and rank_from_top <= 2:
        return "Wall"
    if 1.1 <= W < 1.3 and lo > 1.0:
        return "Weak wall"
    if lo >= 0.9 and hi <= 1.15 and n_per_side_min >= 300:
        return "Myth"
    return "Not enough tokens to tell"


def placebo_grid(lo: float = 80_000.0, hi: float = 12_000_000.0, step: float = 0.1, skip: float = 0.2,
                 round_levels=ROUND_LEVELS, extra_skip_levels=(), grad_floor_usd: float | None = None):
    """Pseudo-thresholds every `step` log units in [lo, hi], skipping +/- `skip` around round levels,
    extra levels (e.g. 9,820 SOL x median SOLUSD) and points with T*e^-skip below the graduation floor."""
    pts = np.log(lo) + step * np.arange(int(np.floor((np.log(hi) - np.log(lo)) / step + EPS)) + 1)
    lv = np.log(np.array(list(round_levels) + list(extra_skip_levels), dtype=float))
    keep = np.all(np.abs(pts[:, None] - lv[None, :]) >= skip - EPS, axis=1)
    if grad_floor_usd is not None:
        keep &= pts - skip >= np.log(grad_floor_usd)
    return np.exp(pts[keep])


def wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return (np.nan, np.nan, np.nan)
    p = k / n
    den = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return p, c - h, c + h


def pass_through(x: np.ndarray, T: float):
    """Among tokens whose peak reached >= 0.9T, share that reached >= T, with Wilson CI."""
    x = np.asarray(x)
    reach = x >= np.log(0.9 * T)
    k = int((x[reach] >= np.log(T)).sum())
    return (k, int(reach.sum())) + tuple(wilson(k, int(reach.sum())))
