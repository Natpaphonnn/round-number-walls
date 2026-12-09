"""Cohort discovery (prereg §1.1, §1.5): list A = trade-minute sampling, list B = megafilter daily slices.
Resumable: progress and raw results are cached under data/raw and data/meta (gitignored)."""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from . import config, sources

WSOL = "So11111111111111111111111111111111111111112"
STABLES = {WSOL, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
           "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA", "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo",
           "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB"}
FRAME_START = int(pd.Timestamp("2026-08-01T00:00Z").timestamp())
FRAME_END = int(pd.Timestamp("2026-12-10T00:00Z").timestamp())
COHORT_START = int(pd.Timestamp("2026-08-01T00:00Z").timestamp())
COHORT_END = int(pd.Timestamp("2026-11-01T00:00Z").timestamp())   # exclusive (31 Oct inclusive)
SEED = 20261209
MAX_MINUTES = 15_000
BATCH = 500
WALLCLOCK_STOP = int(pd.Timestamp("2026-12-10T06:00Z").timestamp())
SCREEN_CAP = 80_000
TOTAL_PROJECTION_CAP = 140_000

STATE = config.META / "discovery_state.json"
TRADE_POOLS = config.RAW / "trade_sample_pools.parquet"    # minute, pool_address (pumpswap only)
POOL_META = config.RAW / "pools_meta.parquet"
MEGAFILTER = config.RAW / "megafilter_pools.parquet"
COHORT = config.DERIVED / "cohort.parquet"


def minute_order(frame_start=FRAME_START, frame_end=FRAME_END, seed=SEED) -> np.ndarray:
    minutes = np.arange(frame_start, frame_end, 60, dtype=np.int64)
    return np.random.default_rng(seed).permutation(minutes)


def _load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"next_index": 0, "deferred": [], "done": False,
                                                                 "stop_reason": None}


def _save_state(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st))


def sample_minute(cg, m: int, pages: int = 2) -> list[str]:
    pools, cursor = [], None
    for _ in range(pages):
        p = {"from": int(m), "to": int(m) + 59, "per_page": 300}
        if cursor:
            p["cursor"] = cursor
        js = cg.get(f"/onchain/networks/solana/tokens/{WSOL}/trades/range", p)
        pools += [d["attributes"]["pool_address"] for d in js.get("data", [])
                  if d["attributes"].get("pool_dex") == "pumpswap"]
        cursor = (js.get("meta") or {}).get("next_cursor")
        if not cursor:
            break
    return sorted(set(pools))


def resolve_pools(cg, addrs) -> pd.DataFrame:
    """pools/multi for unseen addresses; cached. Returns metadata for all requested addresses known to CG."""
    meta = pd.read_parquet(POOL_META) if POOL_META.exists() else pd.DataFrame(columns=sources.POOL_COLS + ["fetched_at"])
    todo = sorted(set(addrs) - set(meta.pool_address))
    rows = []
    for i in range(0, len(todo), 50):
        js = cg.pools_multi(todo[i:i + 50])
        df = sources.parse_megafilter(js)
        df["source"] = "pools_multi"
        df["fetched_at"] = int(time.time())
        rows.append(df)
        seen = set(df.pool_address)
        miss = [a for a in todo[i:i + 50] if a not in seen]   # unknown to CoinGecko: remember, don't re-ask
        if miss:
            rows.append(pd.DataFrame({"pool_address": miss, "base_mint": None, "quote_mint": None, "dex": None,
                                      "pool_created_at": -1, "source": "pools_multi_unknown",
                                      "fetched_at": int(time.time())}))
    if rows:
        meta = pd.concat([meta] + rows, ignore_index=True).drop_duplicates("pool_address", keep="last")
        meta["pool_created_at"] = meta["pool_created_at"].astype("int64")
        POOL_META.parent.mkdir(parents=True, exist_ok=True)
        meta.to_parquet(POOL_META)
    return meta[meta.pool_address.isin(addrs)]


def in_cohort(meta: pd.DataFrame, t0=COHORT_START, t1=COHORT_END) -> pd.DataFrame:
    m = meta[(meta.dex == "pumpswap") & (meta.pool_created_at >= t0) & (meta.pool_created_at < t1)
             & (meta.quote_mint == WSOL) & ~meta.base_mint.isin(STABLES)]
    return m


def run_trade_sampling(cg, log=print, screened_pass_rate: float = 0.25):
    """List A. Processes the seeded minute order in batches until a stopping rule (prereg §1.5) fires."""
    st = _load_state()
    order = minute_order()
    found = pd.read_parquet(TRADE_POOLS) if TRADE_POOLS.exists() else pd.DataFrame(columns=["minute", "pool_address"])
    while not st["done"]:
        n_done = st["next_index"] - len(st["deferred"])
        if n_done >= MAX_MINUTES:
            st.update(done=True, stop_reason="max_minutes"); break
        if time.time() >= WALLCLOCK_STOP:
            st.update(done=True, stop_reason="wallclock"); break
        batch = order[st["next_index"]: st["next_index"] + BATCH]
        if len(batch) == 0:
            st.update(done=True, stop_reason="frame_exhausted"); break
        new = []
        for m in batch:
            if m + 60 > time.time():          # minute not yet in the past: defer (recorded)
                st["deferred"].append(int(m)); continue
            for p in sample_minute(cg, int(m)):
                new.append((int(m), p))
        st["next_index"] += len(batch)
        if new:
            found = pd.concat([found, pd.DataFrame(new, columns=["minute", "pool_address"])], ignore_index=True)
            found.to_parquet(TRADE_POOLS)
        meta = resolve_pools(cg, found.pool_address.unique())
        cohort_n = int(in_cohort(meta).base_mint.nunique())
        used = cg.total_calls()
        projected_total = used + cohort_n + 6 * screened_pass_rate * cohort_n
        log(f"[trades] minutes={st['next_index'] - len(st['deferred'])} deferred={len(st['deferred'])} "
            f"pumpswap_pools_seen={found.pool_address.nunique()} cohort_tokens={cohort_n} calls_total={used} "
            f"projected_total={projected_total:.0f}")
        if cohort_n >= SCREEN_CAP:
            st.update(done=True, stop_reason="screen_cap")
        elif projected_total >= TOTAL_PROJECTION_CAP:
            st.update(done=True, stop_reason="total_projection_cap")
        _save_state(st)
    _save_state(st)
    log(f"[trades] stopped: {st['stop_reason']}")
    return st


def run_megafilter(cg, log=print):
    """List B: megafilter daily slices over the cohort creation window (cached once complete)."""
    if MEGAFILTER.exists():
        return pd.read_parquet(MEGAFILTER)
    df = sources.megafilter_pools(cg, COHORT_START, COHORT_END, dexes="pumpswap", slice_h=24, overlap_h=2)
    df["fetched_at"] = int(time.time())
    MEGAFILTER.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(MEGAFILTER)
    log(f"[megafilter] pools={len(df)} calls_total={cg.total_calls()}")
    return df


def build_cohort() -> pd.DataFrame:
    """Union of lists A and B; one pool per token (earliest-created PumpSwap pool); flags per list."""
    meta = pd.read_parquet(POOL_META)
    trades = pd.read_parquet(TRADE_POOLS)
    mf = pd.read_parquet(MEGAFILTER)
    a = in_cohort(meta[meta.pool_address.isin(trades.pool_address)]).assign(found_by_trades=True)
    b = in_cohort(mf.assign(quote_mint=mf.quote_mint)).assign(found_by_megafilter=True)
    allp = pd.concat([a, b], ignore_index=True)
    allp = allp.sort_values("pool_created_at").drop_duplicates("pool_address")
    allp = allp.drop(columns=["found_by_trades", "found_by_megafilter"], errors="ignore")
    allp["found_by_trades_pool"] = allp.pool_address.isin(a.pool_address)
    allp["found_by_megafilter_pool"] = allp.pool_address.isin(b.pool_address)
    # token-level flags: a token is "found" by a list if any of its cohort pools was
    tok_a = set(a.base_mint); tok_b = set(b.base_mint)
    coh = allp.sort_values("pool_created_at").drop_duplicates("base_mint", keep="first").copy()
    coh["found_by_trades"] = coh.base_mint.isin(tok_a)
    coh["found_by_megafilter"] = coh.base_mint.isin(tok_b)
    coh["creation_day"] = (coh.pool_created_at // 86400).astype("int64")
    config.DERIVED.mkdir(parents=True, exist_ok=True)
    coh.to_parquet(COHORT)
    return coh
