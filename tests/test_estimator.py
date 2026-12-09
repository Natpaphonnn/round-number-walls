"""Synthetic-data tests (prereg: 'a known wall is recovered; no-wall data gives ratio ~ 1')."""
import numpy as np
import pytest

from rnw import estimator as est

T = 1_000_000.0
LN_T = np.log(T)
ALPHA = 1.0  # density of x = ln(mcap) proportional to exp(-ALPHA x): heavy, power-law-like tail


def sample(n, rng, alpha=ALPHA, lo=np.log(200_000)):
    return lo + rng.exponential(1 / alpha, n)


def add_wall(x, rng, q, lnT=LN_T, side=0.10):
    """Move a share q of tokens peaking in [ln T, ln T + side) to just below ln T (uniform)."""
    x = x.copy()
    above = np.flatnonzero((x >= lnT) & (x < lnT + side))
    move = above[rng.random(len(above)) < q]
    x[move] = lnT - side * rng.random(len(move))
    return x


def true_W(q, alpha=ALPHA, side=0.10):
    nb = np.exp(alpha * side) - 1      # expected mass below (relative)
    na = 1 - np.exp(-alpha * side)     # expected mass above
    return (nb + q * na) / ((1 - q) * nb)


def test_raw_ratio_exceeds_one_without_wall_but_W_does_not():
    rng = np.random.default_rng(1)
    x = sample(2_000_000, rng)
    fit = est.fit_threshold(x, T)
    assert fit.raw_ratio == pytest.approx(np.exp(0.1), rel=0.03)  # ~1.105 with alpha=1: raw ratio is biased
    assert fit.W == pytest.approx(1.0, abs=0.03)
    assert abs(fit.b) / fit.cf[fit.own].sum() < 0.03


def test_steeper_tail_raw_ratio_about_1_3_W_still_one():
    rng = np.random.default_rng(2)
    x = sample(3_000_000, rng, alpha=2.6)
    fit = est.fit_threshold(x, T)
    assert fit.raw_ratio > 1.25
    assert fit.W == pytest.approx(1.0, abs=0.04)


@pytest.mark.parametrize("q", [0.2, 0.4])
def test_known_wall_is_recovered(q):
    rng = np.random.default_rng(3)
    x = add_wall(sample(2_000_000, rng), rng, q)
    fit = est.fit_threshold(x, T)
    assert fit.W == pytest.approx(true_W(q), rel=0.06)
    assert fit.b > 0 and fit.m > 0
    assert fit.b == pytest.approx(fit.m, rel=0.25)  # mass moved from above to below


@pytest.mark.parametrize("order,bw,half,excl", [(2, 0.05, 0.6, (-0.15, 0.10)), (4, 0.05, 0.6, (-0.15, 0.10)),
                                                 (3, 0.025, 0.6, (-0.15, 0.10)), (3, 0.10, 0.8, (-0.20, 0.15)),
                                                 (3, 0.05, 0.45, (-0.10, 0.10))])
def test_robustness_specs_recover_wall(order, bw, half, excl):
    rng = np.random.default_rng(4)
    x = add_wall(sample(2_000_000, rng), rng, 0.3)
    fit = est.fit_threshold(x, T, est.Spec(order=order, bw=bw, half=half, excl=excl))
    assert fit.W == pytest.approx(true_W(0.3), rel=0.08)


def test_bootstrap_ci_null_covers_one_and_wall_excludes_it():
    rng = np.random.default_rng(5)
    n = 120_000                       # ~ 2,500 tokens per headline side at $1M
    days = rng.integers(0, 92, n)     # 92 creation days (Aug-Oct)
    x0 = sample(n, rng)
    fit0, ci0, p0, _ = est.wall_ratio_ci(x0, days, T, B=300)
    assert ci0[0] < 1 < ci0[1]
    x1 = add_wall(x0, rng, 0.35)
    fit1, ci1, p1, _ = est.wall_ratio_ci(x1, days, T, B=300)
    assert ci1[0] > 1.1 and p1 < 0.01
    assert ci1[0] < true_W(0.35) < ci1[1]


def test_verdict_words():
    assert est.verdict(1.5, (1.2, 1.9), 400, 1) == "Wall"
    assert est.verdict(1.5, (1.2, 1.9), 400, 3) == "Not enough tokens to tell"
    assert est.verdict(1.2, (1.05, 1.4), 400, 5) == "Weak wall"
    assert est.verdict(1.0, (0.92, 1.1), 350, 8) == "Myth"
    assert est.verdict(1.0, (0.92, 1.1), 250, 8) == "Not enough tokens to tell"


def test_pooled_stack_recovers_common_wall_and_null():
    rng = np.random.default_rng(6)
    Ts = [100_000.0, 500_000.0, 1_000_000.0, 5_000_000.0, 10_000_000.0]
    x = sample(3_000_000, rng, lo=np.log(40_000))
    xw = x.copy()
    for t in Ts:
        xw = add_wall(xw, rng, 0.3, lnT=np.log(t))
    pooled_null = est.fit_pooled({t: x for t in Ts})
    pooled_wall = est.fit_pooled({t: xw for t in Ts})
    assert pooled_null.W == pytest.approx(1.0, abs=0.03)
    assert pooled_wall.W == pytest.approx(true_W(0.3), rel=0.06)


def test_placebo_grid_as_preregistered():
    p = est.placebo_grid()
    assert len(p) == 15
    assert all(abs(np.log(v) - np.log(r)) >= 0.2 - 1e-9 for v in p for r in est.ROUND_LEVELS)
    assert len(est.placebo_grid(step=0.05)) == 29


def test_wilson_and_pass_through():
    p, lo, hi = est.wilson(50, 100)
    assert p == 0.5 and lo == pytest.approx(0.4038, abs=1e-3) and hi == pytest.approx(0.5962, abs=1e-3)
    x = np.log([850_000, 950_000, 990_000, 1_000_000, 1_200_000, 2_000_000])
    k, n, *_ = est.pass_through(x, 1_000_000)
    assert (k, n) == (3, 5)


def test_holm():
    adj = est.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.5})
    assert adj == {"a": 0.04, "c": 0.09, "b": 0.09, "d": 0.5}
