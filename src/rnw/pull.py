"""Screen + fine pulls + peak records (prereg §2–§4). Takes any pool list in sources.POOL_COLS schema.
Raw OHLCV is cached per pool under data/raw (gitignored) with fetch timestamps. Resumable."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from . import config, mcap
from .estimator import FINE_SCREEN_USD

SNAPSHOT_NOT_BEFORE = int(pd.Timestamp("2026-12-10T00:00Z").timestamp())   # prereg §1.3 (40-day rule)
DAY_DIR = config.RAW / "ohlcv_day"
FINE_DIR = config.RAW / "ohlcv_fine"
SUPPLY = config.RAW / "supply.parquet"
SOLUSD = config.RAW / "solusd_hourly.parquet"
PEAKS = config.DERIVED / "peaks_blind.parquet"
COLS = mcap.OHLCV_COLS


class SnapshotTooEarly(RuntimeError):
    pass


def _rows(lst):
    return pd.DataFrame(lst, columns=COLS).astype({"ts": "int64"}) if lst else pd.DataFrame(columns=COLS)


def daily_ohlcv(cg, pool: str, mint: str, created_at: int) -> pd.DataFrame:
    f = DAY_DIR / f"{pool}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    if time.time() < SNAPSHOT_NOT_BEFORE:
        raise SnapshotTooEarly("daily screen may not run before 2026-12-10 00:00 UTC (prereg §1.3)")
    fetched_at, parts, before = int(time.time()), [], None
    for _ in range(4):           # each call covers <= 6 months; cohort pools are < 5 months old at snapshot
        df = _rows(cg.pool_ohlcv(pool, "day", token=mint, before=before, limit=1000))
        if not len(df):
            break
        parts.append(df)
        oldest = int(df.ts.min())
        if oldest <= created_at + 86400:
            break
        before = oldest - 1
    out = pd.concat(parts).drop_duplicates("ts").sort_values("ts") if parts else _rows([])
    out["fetched_at"] = fetched_at
    DAY_DIR.mkdir(parents=True, exist_ok=True)
    out.to_parquet(f)
    return out


def screened_peak_usd(daily: pd.DataFrame) -> float:
    return float(daily["h"].max()) * mcap.NOMINAL_SUPPLY if len(daily) else 0.0


class FineFetcher:
    """Caches hourly-by-day and minute-by-hour pulls for one pool; persisted to one parquet per pool."""

    def __init__(self, cg, pool, mint):
        self.cg, self.pool, self.mint = cg, pool, mint
        self.f = FINE_DIR / f"{pool}.parquet"
        self.cache = pd.read_parquet(self.f) if self.f.exists() else pd.DataFrame(columns=COLS + ["kind", "key"])
        self.dirty = False

    def _get(self, kind, key, fetch):
        hit = self.cache[(self.cache.kind == kind) & (self.cache.key == key)]
        if len(hit) or ((self.cache.kind == f"{kind}_empty") & (self.cache.key == key)).any():
            return hit[COLS].reset_index(drop=True)
        df = fetch()
        tag = df.assign(kind=kind, key=key) if len(df) else pd.DataFrame(
            [{**{c: np.nan for c in COLS}, "kind": f"{kind}_empty", "key": key}])
        self.cache = pd.concat([self.cache, tag], ignore_index=True)
        self.dirty = True
        return df

    def hourly_for_day(self, day_ts: int) -> pd.DataFrame:
        def fetch():
            df = _rows(self.cg.pool_ohlcv(self.pool, "hour", token=self.mint, before=day_ts + 86399, limit=24))
            return df[(df.ts >= day_ts) & (df.ts < day_ts + 86400)]
        return self._get("hour", int(day_ts), fetch)

    def minutes_for_hour(self, hour_ts: int) -> pd.DataFrame:
        def fetch():
            df = _rows(self.cg.pool_ohlcv(self.pool, "minute", token=self.mint, before=hour_ts + 3599, limit=60))
            return df[(df.ts >= hour_ts) & (df.ts < hour_ts + 3600)]
        return self._get("minute", int(hour_ts), fetch)

    def save(self):
        if self.dirty:
            FINE_DIR.mkdir(parents=True, exist_ok=True)
            self.cache.assign(fetched_at=int(time.time())).to_parquet(self.f)


def token_supply(rpc, mints) -> pd.DataFrame:
    sup = pd.read_parquet(SUPPLY) if SUPPLY.exists() else pd.DataFrame(columns=["mint", "amount", "decimals", "ui", "fetched_at"])
    todo = [m for m in dict.fromkeys(mints) if m not in set(sup.mint)]
    rows = []
    for i, m in enumerate(todo):
        try:
            a, d, ui = rpc.token_supply(m)
            rows.append({"mint": m, "amount": str(a), "decimals": d, "ui": ui, "fetched_at": int(time.time())})
        except RuntimeError:
            rows.append({"mint": m, "amount": None, "decimals": None, "ui": np.nan, "fetched_at": int(time.time())})
        if rows and (len(rows) % 200 == 0 or i == len(todo) - 1):
            sup = pd.concat([sup, pd.DataFrame(rows)], ignore_index=True); rows = []
            SUPPLY.parent.mkdir(parents=True, exist_ok=True); sup.to_parquet(SUPPLY)
    return sup


def solusd_at(ts) -> np.ndarray:
    s = pd.read_parquet(SOLUSD).sort_values("ts")
    idx = np.searchsorted(s.ts.values, np.asarray(ts, dtype="int64"), side="right") - 1
    idx = np.clip(idx, 0, len(s) - 1)
    return s.solusd.values[idx]


def peak_record(cg, row, supply_ui: float | None) -> dict:
    """Screen + (if >= $250k) fine pulls for one pool. Returns the peak record (no printing)."""
    pool, mint = row.pool_address, row.base_mint
    daily = daily_ohlcv(cg, pool, mint, int(row.pool_created_at))
    rec = {"pool_address": pool, "base_mint": mint, "pool_created_at": int(row.pool_created_at),
           "creation_day": int(row.pool_created_at) // 86400,
           "found_by_trades": bool(getattr(row, "found_by_trades", False)),
           "found_by_megafilter": bool(getattr(row, "found_by_megafilter", False)),
           "in_onchain_list": bool(getattr(row, "in_onchain_list", False)),
           "n_daily": len(daily), "snapshot_ts": int(daily.fetched_at.iloc[0]) if len(daily) else int(time.time())}
    rec["screen_peak_usd"] = screened_peak_usd(daily)
    rec["fine_pulled"] = rec["screen_peak_usd"] >= FINE_SCREEN_USD
    for q in (7, 14, 30):
        rec[f"settled_{q}"] = bool(len(daily)) and mcap.is_settled(daily, rec["snapshot_ts"], quiet_days=q)
    if not rec["fine_pulled"]:
        return rec
    S = supply_ui if supply_ui and np.isfinite(supply_ui) and supply_ui > 0 else np.nan
    rec["supply"] = S
    rec["supply_flag"] = bool(np.isfinite(S) and mcap.supply_flag(S))
    ff = FineFetcher(cg, pool, mint)
    r = mcap.primary_peak_bnb(daily, ff.hourly_for_day, ff.minutes_for_hour)
    hc_price, hc_ts, _ = mcap.hourly_close_peak_bnb(daily, ff.hourly_for_day)
    ff.save()
    rec.update(primary_price=r["price"], primary_ts=r["ts"], hours_visited=r["hours_visited"],
               days_fetched=r["days_fetched"], capped=r["capped"], hh_price=r["hourly_high"], hh_ts=r["hourly_high_ts"],
               hc_price=hc_price, hc_ts=hc_ts)
    for k in ("primary", "hh", "hc"):
        p, t = rec[f"{k}_price"], rec[f"{k}_ts"]
        rec[f"{k}_mcap_usd"] = p * S if p is not None and np.isfinite(S) else np.nan
        rec[f"{k}_solusd"] = float(solusd_at([t])[0]) if t is not None else np.nan
    rec["first_open_mcap_usd"] = float(daily.o.iloc[0]) * S if len(daily) and np.isfinite(S) else np.nan
    return rec
