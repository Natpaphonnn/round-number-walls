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


def test_verdict_words_r3_order():
    assert est.verdict(1.5, (1.2, 1.9), 400, 1) == "Wall"
    assert est.verdict(1.5, (1.2, 1.9), 400, 2) == "Wall"            # all but one placebo
    assert est.verdict(1.5, (1.2, 1.9), 400, 3) == "Weak wall"       # rank fails -> falls to row 3
    assert est.verdict(1.35, (1.05, 1.70), 400, 1) == "Weak wall"    # R3 gap case 1
    assert est.verdict(1.06, (1.01, 1.11), 5000, 9) == "No meaningful wall (Myth)"  # R3 gap case 2: row 2 first
    assert est.verdict(1.0, (0.92, 1.1), 350, 8) == "No meaningful wall (Myth)"
    assert est.verdict(1.0, (0.92, 1.1), 250, 8) == "Not enough tokens to tell"
    assert est.verdict(0.8, (0.7, 0.95), 250, 15) == "Reverse"
    assert est.verdict(1.2, (0.95, 1.5), 150, 4) == "Not enough tokens to tell"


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
    assert len(est.placebo_grid(step=0.1)) == 8
    p = est.placebo_grid()                                    # step 0.05, asymmetric skip
    assert len(p) == 22
    for v in p:
        for r in est.ROUND_LEVELS:
            d = np.log(v) - np.log(r)
            assert d <= -0.25 + 1e-9 or d >= 0.20 - 1e-9
    floor = max(est.FINE_SCREEN_USD, est.GRAD_FLOOR_SOL * 124.42)  # SOL max Aug-Oct 2026 (CoinGecko hourly)
    pf = est.placebo_grid(data_floor_usd=floor)
    assert len(pf) == 16
    assert np.all(np.log(pf) - 0.6 >= np.log(floor) - 1e-9)


def test_wilson_and_pass_through():
    p, lo, hi = est.wilson(50, 100)
    assert p == 0.5 and lo == pytest.approx(0.4038, abs=1e-3) and hi == pytest.approx(0.5962, abs=1e-3)
    x = np.log([850_000, 950_000, 990_000, 1_000_000, 1_200_000, 2_000_000])
    k, n, *_ = est.pass_through(x, 1_000_000)
    assert (k, n) == (3, 5)


def test_holm():
    adj = est.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.5})
    assert adj == {"a": 0.04, "c": 0.09, "b": 0.09, "d": 0.5}


def test_spec_assertion_on_window_and_bin_width():
    with pytest.raises(ValueError):
        est.bin_edges(0.0, 0.45, 0.10)
    with pytest.raises(ValueError):
        est.fit_threshold(np.log(np.full(10, 1e6)), T, est.Spec(half=0.45, bw=0.10))


def test_zero_count_excluded_bins_fit_cleanly():
    """R3 Q7 #1: dummied bins with zero counts must not break the fit (fit on non-dummied bins only)."""
    rng = np.random.default_rng(7)
    x = sample(400_000, rng)
    # empty the whole own excluded window below T and the other-level window of $2M's neighbour bins
    x = x[~((x >= LN_T - 0.15) & (x < LN_T))]
    fit = est.fit_threshold(x, T)
    assert np.all(np.isfinite(fit.cf)) and np.all(fit.cf > 0)
    assert fit.n_below == 0 and fit.W == 0.0
    # sparse high threshold: many zero bins everywhere, still a finite fit
    xs = sample(3_000, rng)
    fit10 = est.fit_threshold(xs, 10_000_000.0, est.Spec(order=2))
    assert np.all(np.isfinite(fit10.cf))


def test_bootstrap_failures_are_counted_and_stop_above_1pct():
    draws = np.r_[np.full(995, 1.1), [np.nan] * 3, [np.inf] * 2]
    f = est.draw_failures(draws)
    assert f["failed"] == 3 and f["infinite_or_zero"] == 2 and f["share_bad"] == 0.005
    est.ci_and_p(1.1, draws)                       # 0.5%: fine
    with pytest.raises(est.BootstrapFailure):
        est.ci_and_p(1.1, np.r_[np.full(980, 1.1), [np.nan] * 20])


def test_sol_space_wall_under_varying_sol_price_is_not_a_usd_wall():
    """R3: a wall at 10,000 SOL with SOL price varying $71-$124 must be recovered in SOL space and must NOT show
    as a USD wall at $1M. Clean subsample: with R3's bounds (SOL < 90.5 or > 110.5) the SOL wall's own +/-0.10
    spread still reaches $1M's headline window and pulls USD W below 1 (~0.90: conservative, never a false USD
    wall); with the strict bounds (SOL < 81.9 or > 122.1, |ln(1e4*SOL/1e6)| >= 0.20) USD W is ~1."""
    rng = np.random.default_rng(8)
    n = 3_000_000
    ln_sol_T = np.log(10_000.0)
    x_sol = np.log(2_000.0) + rng.exponential(1.0, n)
    x_sol = add_wall(x_sol, rng, 0.35, lnT=ln_sol_T)
    sol_price = rng.uniform(71.0, 124.4, n)
    x_usd = x_sol + np.log(sol_price)
    w_sol = est.fit_threshold(x_sol, 10_000.0).W
    w_usd = est.fit_threshold(x_usd, T).W
    assert w_sol == pytest.approx(true_W(0.35), rel=0.06)
    assert w_usd < 1.1                          # below the "Weak wall"/"Wall" effect sizes
    clean = (sol_price < est.CLEAN_SOL_BOUNDS[0]) | (sol_price > est.CLEAN_SOL_BOUNDS[1])
    w_usd_clean = est.fit_threshold(x_usd[clean], T).W
    w_sol_clean = est.fit_threshold(x_sol[clean], 10_000.0).W
    assert w_usd_clean < 1.0                    # spill-over is conservative: no false USD wall
    assert w_sol_clean == pytest.approx(true_W(0.35), rel=0.08)
    strict = (sol_price < est.STRICT_SOL_BOUNDS[0]) | (sol_price > est.STRICT_SOL_BOUNDS[1])
    assert est.fit_threshold(x_usd[strict], T).W == pytest.approx(1.0, abs=0.04)
    assert est.fit_threshold(x_sol[strict], 10_000.0).W == pytest.approx(true_W(0.35), rel=0.08)


def test_pass_through_counterfactual_matches_observed_without_wall():
    rng = np.random.default_rng(9)
    x = sample(2_000_000, rng)
    fit = est.fit_threshold(x, T)
    r = est.pass_through_cf(fit, x)
    assert r["observed"] == pytest.approx(r["counterfactual"], abs=0.01)
    xw = add_wall(x, rng, 0.4)
    rw = est.pass_through_cf(est.fit_threshold(xw, T), xw)
    assert rw["observed"] < rw["counterfactual"] - 0.03


def test_clean_subsample_reverse_needs_strict_bounds():
    assert est.clean_subsample_verdict("Reverse", "Reverse") == "Reverse"
    assert est.clean_subsample_verdict("Reverse", "Not enough tokens to tell") == "not separable"
    assert est.clean_subsample_verdict("Weak wall", "Reverse") == "Weak wall"


def test_pass_through_prereg_levels():
    x = np.log([0.90e6, 0.91e6, 0.99e6, 1.0e6, 1.2e6])
    r = est.pass_through_prereg(x, 1e6)        # reach level = 1e6 * e^-0.10 = 904,837
    assert (r["k"], r["n"]) == (2, 4)
