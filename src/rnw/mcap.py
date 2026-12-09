"""Market cap, supply flags, settled rule and peak extraction (prereg §2–§4). Network-free."""
from __future__ import annotations

import numpy as np
import pandas as pd

NOMINAL_SUPPLY = 1_000_000_000
SUPPLY_TOL = 0.001          # flag if |S - 1e9| / 1e9 > 0.1%
MINUTE_VOL_FLOOR = 500.0    # USD per minute candle (primary peak)
GRADUATION_MCAP_SOL = 410.88
GRADUATION_FLOOR_SOL = 620.0
OHLCV_COLS = ["ts", "o", "h", "l", "c", "v"]


def market_cap(price_usd, supply):
    """Market cap = USD price x total supply (FDV). Vectorised."""
    p = np.asarray(price_usd, dtype=float)
    s = np.asarray(supply, dtype=float)
    if np.any(s <= 0) or np.any(~np.isfinite(s)):
        raise ValueError("supply must be positive and finite")
    return p * s


def supply_flag(supply, nominal=NOMINAL_SUPPLY, tol=SUPPLY_TOL):
    """True where total supply deviates from nominal by more than tol (relative)."""
    s = np.asarray(supply, dtype=float)
    return np.abs(s - nominal) / nominal > tol


def sol_equivalent(mcap_usd, solusd):
    return np.asarray(mcap_usd, dtype=float) / np.asarray(solusd, dtype=float)


def below_graduation_floor(peak_mcap_usd, solusd_at_peak, floor_sol=GRADUATION_FLOOR_SOL):
    """True = drop (peak below 620 SOL-equivalent), prereg §4.2."""
    return sol_equivalent(peak_mcap_usd, solusd_at_peak) < floor_sol


def _df(rows) -> pd.DataFrame:
    df = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows, columns=OHLCV_COLS)
    return df.sort_values("ts").reset_index(drop=True)


def is_settled(daily, snapshot_ts: int, quiet_days: int = 14, drawdown: float = 0.5) -> bool:
    """Prereg §4.1: settled if no new running high in the `quiet_days` before snapshot
    OR last daily close <= drawdown x running high. `daily` rows: ts (day start, s), o, h, l, c, v."""
    d = _df(daily)
    if d.empty:
        return False
    run = d["h"].astype(float).cummax()
    new_high = d["h"].astype(float) > run.shift(fill_value=-np.inf)  # day sets a strictly new running high
    last_new_high_ts = int(d.loc[new_high, "ts"].max())
    quiet = last_new_high_ts + 86_400 <= snapshot_ts - quiet_days * 86_400  # whole day ended before window
    deep = float(d["c"].iloc[-1]) <= drawdown * float(run.iloc[-1])
    return bool(quiet or deep)


def top_days(daily, k: int = 3) -> list[int]:
    """Day-start timestamps of the k days with the highest daily high."""
    d = _df(daily)
    return [int(t) for t in d.nlargest(k, "h")["ts"]]


def primary_peak_price(minutes, vol_floor: float = MINUTE_VOL_FLOOR):
    """Highest minute close among minutes with volume >= floor. Returns (price, ts) or (None, None)."""
    m = _df(minutes)
    q = m[m["v"] >= vol_floor]
    if q.empty:
        return None, None
    i = q["c"].idxmax()
    return float(q.at[i, "c"]), int(q.at[i, "ts"])


MAX_MINUTE_HOURS = 8


def primary_peak_bnb(daily, fetch_hourly_for_day, fetch_minutes_for_hour, vol_floor: float = MINUTE_VOL_FLOOR,
                     max_hours: int = MAX_MINUTE_HOURS):
    """Primary peak (prereg §3, R3 Q7 #5): highest minute close with volume >= floor, found exactly by
    branch-and-bound. Hours are visited in descending hourly high; hourly candles are fetched day by day in
    descending daily high (a daily high bounds every hour in it). Stop when the next hour's high (or next
    unfetched day's high) is <= the best qualifying close so far. At most `max_hours` minute pulls (cap).
    Returns dict(price, ts, hours_visited, days_fetched, capped, hourly_high, hourly_high_ts)."""
    days = _df(daily).sort_values(["h", "ts"], ascending=[False, True]).reset_index(drop=True)
    hours = pd.DataFrame(columns=OHLCV_COLS)
    visited: set[int] = set()
    best, best_ts, n_hours, n_days, capped = -np.inf, None, 0, 0, False
    while True:
        next_day_high = float(days.at[n_days, "h"]) if n_days < len(days) else -np.inf
        cand = hours[~hours["ts"].isin(visited)]
        top = cand.loc[cand["h"].astype(float).idxmax()] if len(cand) else None
        top_high = float(top["h"]) if top is not None else -np.inf
        if next_day_high > top_high:            # an unfetched day may hold a higher hour
            if next_day_high <= best:
                break
            hr = _df(fetch_hourly_for_day(int(days.at[n_days, "ts"])))
            n_days += 1
            hours = pd.concat([hours, hr], ignore_index=True) if len(hours) else hr
            continue
        if top is None or top_high <= best:
            break
        if n_hours >= max_hours:
            capped = True
            break
        visited.add(int(top["ts"]))
        n_hours += 1
        price, ts = primary_peak_price(fetch_minutes_for_hour(int(top["ts"])), vol_floor)
        if price is not None and price > best:
            best, best_ts = price, ts
    hh = hourly_high_peak(hours) if len(hours) else (None, None)
    return {"price": None if best_ts is None else best, "ts": best_ts, "hours_visited": n_hours,
            "days_fetched": n_days, "capped": capped, "hourly_high": hh[0], "hourly_high_ts": hh[1],
            "hourly": hours}


def hourly_high_peak(hourly):
    h = _df(hourly)
    i = h["h"].idxmax()
    return float(h.at[i, "h"]), int(h.at[i, "ts"])


def hourly_close_peak_bnb(daily, fetch_hourly_for_day):
    """Exact max hourly close via branch-and-bound over days in descending daily high (prereg §3b).
    fetch_hourly_for_day(day_ts) -> hourly rows for that day. Returns (price, ts, n_days_fetched)."""
    d = _df(daily).sort_values("h", ascending=False)
    best, best_ts, n = -np.inf, None, 0
    for day_ts, day_high in zip(d["ts"], d["h"]):
        if day_high <= best:
            break
        hr = _df(fetch_hourly_for_day(int(day_ts)))
        n += 1
        if not hr.empty and hr["c"].max() > best:
            i = hr["c"].idxmax()
            best, best_ts = float(hr.at[i, "c"]), int(hr.at[i, "ts"])
    return (None if best_ts is None else best), best_ts, n
