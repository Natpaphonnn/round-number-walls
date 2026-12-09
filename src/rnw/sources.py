"""Pool-list sources. Every source returns the same schema so the fetcher doesn't care where pools came from.

Schema (one row per pool): pool_address, base_mint, quote_mint, dex, pool_created_at (int unix s), source
"""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from .solana_rpc import MIGRATE_DISCRIMINATORS, PUMP_AMM, PUMP_PROGRAM, PUMP_WITHDRAW_AUTHORITY, WSOL, SolanaRPC

POOL_COLS = ["pool_address", "base_mint", "quote_mint", "dex", "pool_created_at", "source"]
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return b"\0" * (len(s) - len(s.lstrip("1"))) + raw


def empty_pool_list() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="int64" if c == "pool_created_at" else "object") for c in POOL_COLS})


def normalise(df: pd.DataFrame) -> pd.DataFrame:
    missing = set(POOL_COLS) - set(df.columns)
    if missing:
        raise ValueError(f"pool list missing columns {missing}")
    out = df[POOL_COLS].copy()
    out["pool_created_at"] = out["pool_created_at"].astype("int64")
    return out.drop_duplicates("pool_address").sort_values("pool_created_at").reset_index(drop=True)


def load_pool_list(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    return normalise(df)


# ---------------- megafilter (CoinGecko) ----------------
def _strip(id_: str | None) -> str | None:
    return id_.split("_", 1)[1] if id_ and "_" in id_ else id_


def parse_megafilter(js: dict) -> pd.DataFrame:
    rows = []
    for d in js.get("data", []):
        a, rel = d["attributes"], d.get("relationships", {})
        rows.append({
            "pool_address": a["address"],
            "base_mint": _strip(rel.get("base_token", {}).get("data", {}).get("id")),
            "quote_mint": _strip(rel.get("quote_token", {}).get("data", {}).get("id")),
            "dex": rel.get("dex", {}).get("data", {}).get("id"),
            "pool_created_at": int(pd.Timestamp(a["pool_created_at"]).timestamp()),
            "source": "megafilter",
        })
    return pd.DataFrame(rows, columns=POOL_COLS) if rows else empty_pool_list()


def megafilter_pools(cg, t0: int, t1: int, dexes: str = "pumpswap", slice_h: float = 24, overlap_h: float = 2,
                     max_pages: int = 500, now: float | None = None) -> pd.DataFrame:
    """Pools created in [t0, t1) via megafilter age-hour slices (overlapping), filtered on exact created_at."""
    now = now or time.time()
    out, s = [], t0
    while s < t1:
        e = min(t1, s + slice_h * 3600)
        age_min = max(0.0, (now - e) / 3600 - overlap_h)
        age_max = (now - s) / 3600 + overlap_h
        for page in range(1, max_pages + 1):
            js = cg.megafilter(networks="solana", dexes=dexes, sort="pool_created_at_desc", page=page,
                               pool_created_hour_min=round(age_min, 3), pool_created_hour_max=round(age_max, 3))
            df = parse_megafilter(js)
            out.append(df)
            if len(df) < 20:
                break
        s = e
    df = pd.concat(out, ignore_index=True) if out else empty_pool_list()
    df = df[(df.pool_created_at >= t0) & (df.pool_created_at < t1)]
    return normalise(df)


# ---------------- on-chain pump.fun -> PumpSwap migrations (Solana RPC) ----------------
def parse_migration_tx(tx: dict) -> dict | None:
    """Find the pump.fun `migrate` instruction (top-level or CPI); return mint, pool, time. None if absent/failed."""
    if not tx or tx.get("meta", {}).get("err") is not None:
        return None
    msg = tx["transaction"]["message"]
    keys = list(msg["accountKeys"])
    la = tx["meta"].get("loadedAddresses") or {}
    keys += la.get("writable", []) + la.get("readonly", [])
    ixs = list(msg["instructions"])
    for inner in tx["meta"].get("innerInstructions") or []:
        ixs += inner["instructions"]
    for ix in ixs:
        if keys[ix["programIdIndex"]] != PUMP_PROGRAM:
            continue
        data = b58decode(ix["data"])
        kind = MIGRATE_DISCRIMINATORS.get(bytes(data[:8]))
        if kind is None or len(ix["accounts"]) < 10:
            continue
        acc = [keys[i] for i in ix["accounts"]]
        # both layouts: [global, withdraw_authority, mint, ...]; the pool is the account right after the
        # PumpSwap program id (index 9 for `migrate`, 10 for `migrate_v2`)
        if acc[1] != PUMP_WITHDRAW_AUTHORITY or PUMP_AMM not in acc[:-1]:
            continue
        pool = acc[acc.index(PUMP_AMM) + 1]
        return {"pool_address": pool, "base_mint": acc[2], "quote_mint": WSOL, "dex": "pumpswap",
                "pool_created_at": int(tx["blockTime"]), "source": f"onchain_{kind}"}
    return None


def slot_at_time(rpc: SolanaRPC, t: int, ref_slot: int | None = None) -> int:
    """Approximate slot whose block time is <= t (secant search on getBlockTime; skips missing slots)."""
    def bt(s):
        for k in range(50):
            try:
                v = rpc.block_time(s + k)
                if v is not None:
                    return s + k, v
            except RuntimeError:
                pass
        raise RuntimeError("no block time near slot %d" % s)
    hi = ref_slot or rpc.slot()
    hi, thi = bt(hi - 200)
    lo = hi - int((thi - t) / 0.4) - 5_000
    for _ in range(30):
        lo, tlo = bt(lo)
        if tlo <= t:
            break
        lo -= int((tlo - t) / 0.4) + 5_000
    for _ in range(40):
        if hi - lo < 50:
            return lo
        mid = lo + int((hi - lo) * (t - tlo) / max(1, thi - tlo))
        mid = min(max(mid, lo + 1), hi - 1)
        mid, tm = bt(mid)
        if tm <= t:
            lo, tlo = mid, tm
        else:
            hi, thi = mid, tm
    return lo


def onchain_migrations(rpc: SolanaRPC, t0: int, t1: int, ref_slot: int | None = None, stats: dict | None = None) -> pd.DataFrame:
    """pump.fun->PumpSwap migrations with block time in [t0, t1), from the migrate instructions.
    Walks getSignaturesForAddress(withdraw_authority) backwards starting from a block at t1."""
    stats = stats if stats is not None else {}
    stats.update(sigs_scanned=0, sigs_failed=0, tx_fetched=0, sig_pages=0)
    start_sig = rpc.first_signature_in_block(slot_at_time(rpc, t1 + 60, ref_slot))
    rows, before = [], start_sig
    while True:
        sigs = rpc.signatures(PUMP_WITHDRAW_AUTHORITY, before=before, limit=1000)
        stats["sig_pages"] += 1
        if not sigs:
            break
        for s in sigs:
            bt = s.get("blockTime")
            if bt is not None and bt < t0:
                break
            if bt is None or bt >= t1:
                continue
            stats["sigs_scanned"] += 1
            if s.get("err") is not None:
                stats["sigs_failed"] += 1
                continue
            stats["tx_fetched"] += 1
            rec = parse_migration_tx(rpc.transaction(s["signature"]))
            if rec:
                rec["signature"] = s["signature"]
                rows.append(rec)
        if sigs[-1].get("blockTime") is not None and sigs[-1]["blockTime"] < t0:
            break
        before = sigs[-1]["signature"]
    if not rows:
        return empty_pool_list()
    df = pd.DataFrame(rows)
    return normalise(df).merge(df[["pool_address", "signature"]], on="pool_address", how="left")
