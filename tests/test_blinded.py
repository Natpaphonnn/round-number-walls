import numpy as np
import pandas as pd
import pytest

from rnw import blinded


def _peaks(n=2000, seed=0):
    rng = np.random.default_rng(seed)
    mc = np.exp(np.log(300_000) + rng.exponential(1.0, n))
    return pd.DataFrame({
        "pool_address": [f"p{i}" for i in range(n)], "pool_created_at": 1_785_000_000 + rng.integers(0, 90 * 86400, n),
        "fine_pulled": True, "screen_peak_usd": mc * 1.2, "primary_mcap_usd": mc, "primary_solusd": rng.uniform(71, 124, n),
        "settled_14": rng.random(n) < 0.9, "capped": False, "supply_flag": False,
        "found_by_trades": rng.random(n) < 0.6, "found_by_megafilter": rng.random(n) < 0.3})


def test_blinded_counts_have_no_split_keys_and_are_symmetric():
    c = blinded.blinded_counts(_peaks())
    blinded.assert_blind(c)
    t = c["thresholds"]["$1M"]
    assert set(t) == {"n_in_0.5T_2T", "n_in_lnT_pm_0.10_combined", "projected_per_side_0.45x", "n_unsettled_in_0.5T_2T"}
    assert t["projected_per_side_0.45x"] == pytest.approx(0.45 * t["n_in_lnT_pm_0.10_combined"], abs=0.05)


def test_assert_blind_rejects_split():
    with pytest.raises(AssertionError):
        blinded.assert_blind({"thresholds": {"$1M": {"n_below": 3}}})


def test_chapman_and_two_list():
    assert blinded.chapman(100, 50, 25) == pytest.approx(101 * 51 / 26 - 1)
    df = pd.DataFrame({"found_by_trades": [1, 1, 0, 1], "found_by_megafilter": [1, 0, 1, 0]}).astype(bool)
    r = blinded.two_list(df)
    assert (r["n_trades"], r["n_megafilter"], r["n_both"], r["n_union"]) == (3, 2, 1, 4)
