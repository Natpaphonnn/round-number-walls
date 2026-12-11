"""Prereg v1.4: §9 robustness runs, §5.6 tiers, §5.7 density test, named supply checks, level scan (synthetic)."""
import numpy as np
import pytest

from rnw import estimator as est, results, robustness as rb, synthetic

S9 = ["peak_hourly_high", "peak_hourly_close", "settled_7d", "settled_30d", "fit_window_pm0.45", "fit_window_pm0.8",
      "bin_width_0.025", "bin_width_0.1", "excluded_window_-0.10_+0.10", "excluded_window_-0.20_+0.15",
      "poly_order_2", "poly_order_4", "drop_supply_flagged", "fee_band_dummies", "megafilter_found_only",
      "trades_only", "union_found", "strict_clean_subsample", "month_2026-08", "month_2026-09", "month_2026-10",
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
    assert r["robustness"]["tier_other_round"]["levels"] == [2.5e6]          # $2M and $3M not estimable
    s = r["robustness_summary"]
    assert s["sentence"] == f"{s['k']} of {s['m']} estimable runs have a CI containing the primary W." and s["m"] >= 20
    counted = [k for k, v in r["robustness"].items() if not k.startswith("tier_")
               and k not in ("density_test_mccrary", "fit_window_pm0.8") and "W" in v and not v.get("too_few_tokens")]
    assert s["m"] == len(counted) and "fit_window_pm0.8" in r["robustness"]    # ±0.8 excluded from m
    assert set(r["checks"]) == {"check_nominal_1B_supply", "check_drop_capped"}
    assert all(c["verdict"] in ("Wall", "Weak wall", "No meaningful wall (Myth)", "Reverse",
                                "Not enough tokens to tell") for c in r["checks"].values())
    assert r["supply_flagged_distribution"]["descriptive"] is True
    assert all("error" in p or "W" in p for p in r["level_scan"]["points"])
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
        h = hl.make_headline(v, 1.1, (0.971, 1.231), 500, a)
        assert h.bound == ("At $1M, the data rule out a wall larger than 1.24× and a reverse effect below 0.97× "
                           "(95% interval).")
    assert hl.bound_line((0.801, 0.954)) == "At $1M, the 95% interval (0.80–0.96×) rules out any wall."
    assert hl.bound_line((1.109, 1.401), "the pooled round levels") == \
        "At the pooled round levels, the 95% interval puts the wall between 1.10× and 1.41×."


def test_guard_design_counts():
    assert rb.undummied_bins(1e6) == (8, 8)
    assert rb.undummied_bins(2e6) == (8, 1) and not rb.estimable(2e6)
    assert rb.undummied_bins(3e6) == (0, 5) and not rb.estimable(3e6)
    assert rb.undummied_bins(2.5e6) == (4, 4) and rb.estimable(2.5e6)
    assert rb.undummied_bins(1e6, est.Spec(bw=0.10)) == (3, 4)
    band = tuple(float(np.log(rb.FEE_SOL * v)) for v in rb.FEE_BAND_SOLUSD)
    assert rb.undummied_bins(1e6, est.Spec(extra_dummy_intervals=(band,))) == (4, 6)   # 11 of 24 bins dummied


def test_guard_in_run_and_scan(wall):
    tok, R = wall
    assert "W" in R["fee_band_dummies"] and R["fee_band_dummies"]["band_usd"][0] == pytest.approx(723_243, rel=1e-4)
    x = np.log(tok.primary_mcap_usd[rb.eligible_mask(tok)])
    r = rb._run(x, tok.creation_day[rb.eligible_mask(tok)], 3e6, 10, est.SEED)
    assert "not estimable" in r["error"] and r["undummied_bins_below_above"] == [0, 5]


def test_pm08_fit_window_is_identical_to_primary(wall):
    tok, R = wall
    m = rb.eligible_mask(tok)
    prim = rb._run(np.log(tok.primary_mcap_usd[m]), tok.creation_day[m], 1e6, 40, est.SEED)
    assert R["fit_window_pm0.8"]["W"] == pytest.approx(prim["W"], rel=1e-9)


def test_supply_distribution():
    tok = synthetic.tokens(q=0.0, n=20_000, seed=3, supply_dev=0.5)
    d = rb.supply_distribution(tok)
    assert d["descriptive"] and d["n_flagged"] == int(tok.supply_flag.sum())
    assert d["quantiles"]["p50"] == pytest.approx(1.5) and d["share_above_1"] == 1.0


def test_too_few_tokens_flag():
    tok = synthetic.tokens(q=0.35, n=60_000, seed=5)
    R = rb.robustness(tok, B=20)
    assert R["megafilter_found_only"]["too_few_tokens"] is (R["megafilter_found_only"]["n_min_side"] < 100)
    small = rb.robustness(synthetic.tokens(q=0.35, n=3_000, seed=5), B=10)
    assert any(r.get("too_few_tokens") for r in small.values())


def test_build_asserts_matching_eligibility():
    tok = synthetic.tokens(q=0.0, n=20_000, seed=9)
    d = tok[rb.eligible_mask(tok)]
    x = np.log(d.primary_mcap_usd.to_numpy())[:-5]
    sol, cl = d.primary_solusd.to_numpy()[:-5], d.creation_day.to_numpy()[:-5]
    with pytest.raises(AssertionError, match="eligibility"):
        results.build(x, x - np.log(sol), sol, cl, {"synthetic": True}, B=10, B_placebo=10, tokens=tok)
