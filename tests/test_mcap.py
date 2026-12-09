import numpy as np
import pandas as pd
import pytest

from rnw import mcap

DAY = 86_400


def test_market_cap_uses_given_supply_not_1b():
    assert mcap.market_cap(0.001, 1_000_000_000) == pytest.approx(1_000_000)
    assert mcap.market_cap(0.001, 999_000_000) == pytest.approx(999_000)
    np.testing.assert_allclose(mcap.market_cap([1e-6, 2e-6], [1e9, 5e8]), [1000, 1000])
    with pytest.raises(ValueError):
        mcap.market_cap(1.0, 0)


def test_supply_flag_threshold_is_0_1_percent():
    s = np.array([1e9, 1e9 * 1.0009, 1e9 * 0.9989, 1e9 * 1.0011, 5e8])
    assert mcap.supply_flag(s).tolist() == [False, False, True, True, True]


def test_graduation_floor_in_sol():
    # 620 SOL floor: $62k at SOL $100 is exactly at the floor (kept); $61k dropped
    assert mcap.below_graduation_floor([61_000, 62_000, 80_000], [100, 100, 100]).tolist() == [True, False, False]


def _daily(highs, closes, t0=0):
    return pd.DataFrame({"ts": [t0 + i * DAY for i in range(len(highs))], "o": closes, "h": highs,
                         "l": closes, "c": closes, "v": [1e4] * len(highs)})


def test_settled_quiet_period():
    d = _daily([1, 5, 3, 3, 3], [1, 4, 3, 3, 3])  # high on day 1, last close 3 > 0.5*5 (not deep)
    snap = 4 * DAY + DAY  # end of day 4
    assert not mcap.is_settled(d, snap, quiet_days=14)
    assert mcap.is_settled(d, 2 * DAY + 14 * DAY, quiet_days=14)  # 14 full days after the high day ends


def test_settled_deep_drawdown():
    d = _daily([1, 5, 3], [1, 4, 2.5])  # last close 2.5 <= 0.5*5
    assert mcap.is_settled(d, 3 * DAY, quiet_days=14)


def test_top_days_hours_and_windows():
    d = _daily([1, 9, 3, 8, 7], [1] * 5)
    assert mcap.top_days(d, 3) == [1 * DAY, 3 * DAY, 4 * DAY]
    w = mcap.minute_windows([10 * 3600, 11 * 3600, 20 * 3600])
    assert w == [(9 * 3600, 13 * 3600), (19 * 3600, 22 * 3600)]


def test_primary_peak_skips_low_volume_minute():
    m = pd.DataFrame({"ts": [0, 60, 120], "o": [1, 1, 1], "h": [1, 9, 2], "l": [1, 1, 1],
                      "c": [1.0, 8.0, 2.0], "v": [600, 100, 700]})
    assert mcap.primary_peak_price(m) == (2.0, 120)  # 8.0 fails the $500 floor
    assert mcap.primary_peak_price(m.assign(v=10)) == (None, None)


def test_hourly_close_branch_and_bound_is_exact_and_prunes():
    d = _daily([10, 9, 2], [5, 5, 1])
    hourly = {0: [(0, 1, 10, 1, 6, 1)], DAY: [(DAY, 1, 9, 1, 8.5, 1)], 2 * DAY: [(2 * DAY, 1, 2, 1, 1.5, 1)]}
    price, ts, n = mcap.hourly_close_peak_bnb(d, lambda day: hourly[day])
    assert (price, ts) == (8.5, DAY)
    assert n == 2  # third day pruned: its daily high 2 <= best close 8.5
