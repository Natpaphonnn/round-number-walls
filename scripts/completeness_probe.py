"""Megafilter completeness probe (<=500 CoinGecko calls): on-chain pump.fun->PumpSwap migrations vs megafilter
for a few fixed hours in Aug-Oct 2026. Prints set overlaps and row counts only; no prices, no peaks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import json
import pandas as pd

from rnw import config, sources
from rnw.cg import CoinGecko
from rnw.solana_rpc import SolanaRPC

WINDOWS = [("2026-08-19T12:00Z", 3), ("2026-09-17T02:00Z", 3), ("2026-10-14T19:00Z", 3)]  # fixed before running
CALL_CAP = 500
OHLCV_SAMPLE_PER_WINDOW = 10

cg, rpc = CoinGecko(), SolanaRPC()
start_calls = cg.total_calls()
out_dir = config.META / "probe"
out_dir.mkdir(parents=True, exist_ok=True)
report = []
for start, hours in WINDOWS:
    t0 = int(pd.Timestamp(start).timestamp()); t1 = t0 + hours * 3600
    f_oc, f_mf = out_dir / f"onchain_{start[:13]}.parquet", out_dir / f"megafilter_{start[:13]}.parquet"
    oc = pd.read_parquet(f_oc) if f_oc.exists() else sources.onchain_migrations(rpc, t0, t1)
    mf = pd.read_parquet(f_mf) if f_mf.exists() else sources.megafilter_pools(cg, t0, t1, dexes="pumpswap", slice_h=hours, overlap_h=1)
    oc.to_parquet(f_oc); mf.to_parquet(f_mf)
    oc_set, mf_set = set(oc.pool_address), set(mf.pool_address)
    hidden = sorted(oc_set - mf_set)
    known = set()
    for i in range(0, len(hidden), 30):
        js = cg.pools_multi(hidden[i:i + 30])
        known |= {d["attributes"]["address"] for d in js.get("data", [])}
    ohlcv_rows = []
    for p in hidden[:OHLCV_SAMPLE_PER_WINDOW]:
        mint = oc.set_index("pool_address").at[p, "base_mint"]
        try:
            ohlcv_rows.append(len(cg.pool_ohlcv(p, "day", token=mint)))
        except Exception as e:
            ohlcv_rows.append(f"err:{str(e)[:40]}")
    r = {"window_utc": f"{start} +{hours}h", "onchain_migrations": len(oc_set), "megafilter_pumpswap": len(mf_set),
         "in_both": len(oc_set & mf_set), "onchain_only": len(hidden), "megafilter_only": len(mf_set - oc_set),
         "onchain_only_known_to_cg_pools_multi": len(known),
         "onchain_only_daily_ohlcv_rows_sample": ohlcv_rows, "cg_calls_so_far": cg.total_calls() - start_calls}
    r["megafilter_only_pools"] = sorted(mf_set - oc_set)
    print(json.dumps(r)); report.append(r)
    if cg.total_calls() - start_calls > CALL_CAP - 60:
        print("stopping: near call cap"); break
(out_dir / "completeness_probe.json").write_text(json.dumps(report, indent=1))
print("total CoinGecko calls used by probe:", cg.total_calls() - start_calls, "| RPC calls:", rpc.calls)
