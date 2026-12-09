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


def test_top_days():
    d = _daily([1, 9, 3, 8, 7], [1] * 5)
    assert mcap.top_days(d, 3) == [1 * DAY, 3 * DAY, 4 * DAY]


def _bnb_fixture(hour_highs, best_close_by_hour, vol=600):
    """One day; hour i has high hour_highs[i]; its minutes have one qualifying close best_close_by_hour[i]."""
    daily = _daily([max(hour_highs)], [1])
    hourly = pd.DataFrame({"ts": [i * 3600 for i in range(len(hour_highs))], "o": 1, "h": hour_highs,
                           "l": 1, "c": 1, "v": 1e4})
    calls = []

    def minutes(h_ts):
        calls.append(h_ts)
        i = h_ts // 3600
        return pd.DataFrame({"ts": [h_ts, h_ts + 60], "o": 1, "h": hour_highs[i], "l": 1,
                             "c": [hour_highs[i], best_close_by_hour[i]], "v": [10, vol]})  # wick minute fails floor
    return daily, (lambda d: hourly), minutes, calls


def test_primary_peak_bnb_finds_best_close_outside_top3_hours():
    # top-3 hours by high are wicks (high 10, 9.5, 9) with poor traded closes; 4th hour (high 8) closes at 7.9
    highs = [10, 9.5, 9, 8, 3]
    closes = [2, 2, 2, 7.9, 3]
    daily, hourly, minutes, calls = _bnb_fixture(highs, closes)
    r = mcap.primary_peak_bnb(daily, hourly, minutes)
    assert r["price"] == 7.9 and r["ts"] == 3 * 3600 + 60
    assert r["hours_visited"] == 4 and not r["capped"]      # 5th hour (high 3) pruned
    assert r["hourly_high"] == 10


def test_primary_peak_bnb_capped_at_8_hours():
    highs = [20 - i for i in range(12)]
    closes = [1.0] * 12
    daily, hourly, minutes, calls = _bnb_fixture(highs, closes)
    r = mcap.primary_peak_bnb(daily, hourly, minutes)
    assert r["capped"] and r["hours_visited"] == 8 and len(calls) == 8 and r["price"] == 1.0


def test_primary_peak_bnb_multi_day_fetches_only_needed_days():
    daily = _daily([10, 2, 6], [1, 1, 1])
    hourly = {0: pd.DataFrame({"ts": [0], "o": 1, "h": [10], "l": 1, "c": 1, "v": 1}),
              DAY: pd.DataFrame({"ts": [DAY], "o": 1, "h": [2], "l": 1, "c": 1, "v": 1}),
              2 * DAY: pd.DataFrame({"ts": [2 * DAY], "o": 1, "h": [6], "l": 1, "c": 1, "v": 1})}
    mins = {0: [(0, 1, 10, 1, 4.0, 900)], 2 * DAY: [(2 * DAY, 1, 6, 1, 5.5, 900)], DAY: [(DAY, 1, 2, 1, 2, 900)]}
    r = mcap.primary_peak_bnb(daily, lambda d: hourly[d], lambda h: mins[h])
    assert r["price"] == 5.5 and r["days_fetched"] == 2  # day with high 2 never fetched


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
