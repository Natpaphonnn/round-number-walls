"""Prereg v1.4: §9 robustness runs, §5.6 tiers, §5.7 density test, named supply checks, level scan (synthetic)."""
import numpy as np
import pytest

from rnw import estimator as est, results, robustness as rb, synthetic

S9 = ["peak_hourly_high", "peak_hourly_close", "settled_7d", "settled_30d", "fit_window_pm0.45", "fit_window_pm0.8",
      "bin_width_0.025", "bin_width_0.1", "excluded_window_-0.10_+0.10", "excluded_window_-0.20_+0.15",
      "poly_order_2", "poly_order_4", "drop_supply_flagged", "fee_band_dummies", "megafilter_found_only",
      "trades_only", "strict_clean_subsample", "month_2026-08", "month_2026-09", "month_2026-10",
      "secondary_dex_cohort"]
NAMED = ["check_nominal_1B_supply", "check_drop_capped", "density_test_mccrary"]


@pytest.fixture(scope="module")
def wall():
    tok = synthetic.tokens(q=0.35, n=60_000, seed=5)
    return tok, rb.robustness(tok, B=40)


def test_every_run_present_with_w_ci_n(wall):
    _, R = wall
    for name in S9 + NAMED:
        assert name in R, name
        r = R[name]
        if "not_run" in r or "error" in r:
            continue
        assert set(("W", "ci", "n_min_side")) <= set(r), name
        assert r["ci"][0] <= r["W"] <= r["ci"][1] or name == "density_test_mccrary", name
    assert "not_run" in R["secondary_dex_cohort"]


def test_runs_recover_the_wall(wall):
    _, R = wall
    ok = [n for n in S9 + NAMED if "W" in R[n] and R[n]["n_min_side"] >= 300]
    assert len(ok) >= 12
    assert all(R[n]["W"] > 1.2 for n in ok), {n: R[n]["W"] for n in ok}
    assert R["density_test_mccrary"]["W"] > 1.2 and R["density_test_mccrary"]["z"] < -2


def test_no_wall_gives_w_near_one():
    tok = synthetic.tokens(q=0.0, n=80_000, seed=6)
    R = rb.robustness(tok, B=30)
    for n in ("poly_order_2", "check_drop_capped", "check_nominal_1B_supply", "settled_30d"):
        assert 0.85 < R[n]["W"] < 1.15, (n, R[n]["W"])
    assert 0.8 < R["density_test_mccrary"]["W"] < 1.25


def test_nominal_supply_check_equals_primary_when_supply_is_1b(wall):
    tok, R = wall
    assert R["check_nominal_1B_supply"]["W"] == pytest.approx(R["settled_30d"]["W"], rel=0.2)
    tok2 = synthetic.tokens(q=0.35, n=60_000, seed=5, supply_dev=0.0)
    R2 = rb.robustness(tok2.assign(supply_flag=False), B=20)
    base = rb._run(np.log(tok2.primary_mcap_usd[rb.eligible_mask(tok2)]), tok2.creation_day[rb.eligible_mask(tok2)], 1e6, 20, est.SEED)
    assert R2["check_nominal_1B_supply"]["W"] == pytest.approx(base["W"], rel=1e-9)


def test_nominal_check_moves_when_supply_differs():
    tok = synthetic.tokens(q=0.35, n=60_000, seed=5, supply_dev=0.5)   # 5% of tokens have 1.5B supply
    R = rb.robustness(tok, B=20)
    assert R["check_nominal_1B_supply"]["W"] != pytest.approx(R["drop_supply_flagged"]["W"], rel=1e-6)


def test_tiers_and_scan_in_build():
    tok = synthetic.tokens(q=0.35, n=60_000, seed=7)
    d = tok[rb.eligible_mask(tok)]
    x, sol = np.log(d.primary_mcap_usd.to_numpy()), d.primary_solusd.to_numpy()
    r = results.build(x, x - np.log(sol), sol, d.creation_day.to_numpy(), {"synthetic": True}, B=40, B_placebo=20,
                      tokens=tok, B_robust=20, B_scan=20)
    for g in ("tier_10^k", "tier_5x10^k", "tier_other_round", "tier_not_round"):
        assert g in r["robustness"]
        assert "W" in r["robustness"][g] or "error" in r["robustness"][g]
    assert r["robustness"]["tier_10^k"]["W"] > r["robustness"]["tier_not_round"]["W"]
    scan = r["level_scan"]
    assert scan["descriptive"] is True and all("verdict" not in p for p in scan["points"])
    Ts = [p["T"] for p in scan["points"]]
    assert 1e6 in Ts and 5e6 in Ts and max(Ts) <= 12e6 and min(Ts) >= scan["floor_usd"] * np.exp(0.6) - 1
    k = np.log(np.array(Ts) / 1e6) / 0.05
    on_grid = np.abs(k - np.round(k)) < 1e-3
    assert np.array_equal(np.diff(np.round(k[on_grid])), np.ones(on_grid.sum() - 1))      # every 0.05 step present
    assert all(p["round"] for p, g in zip(scan["points"], on_grid) if not g)               # off-grid = round levels
    assert {2e6, 2.5e6, 3e6, 5e6, 10e6} <= set(Ts)


def test_bound_line_in_every_headline():
    from rnw import headline as hl
    for v, a in hl.ALL_CASES:
        h = hl.make_headline(v, 1.1, (0.97, 1.24), 500, a)
        assert h.bound == "The data rule out a wall larger than 1.24×."


def test_fee_band_guard_refuses_one_sided_extrapolation():
    tok = synthetic.tokens(q=0.35, n=40_000, seed=8)
    tok["primary_solusd"] = np.random.default_rng(1).uniform(54, 124, len(tok))   # band starts ~$565k
    R = rb.robustness(tok, B=20)
    assert "not estimable" in R["fee_band_dummies"]["error"]
    assert R["fee_band_dummies"]["undummied_bins_below_above"][0] < 3
