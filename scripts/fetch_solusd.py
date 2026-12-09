"""Hourly SOLUSD from CoinGecko (/coins/solana/market_chart/range, interval=hourly, <=100 days per call).
Cached to data/raw/solusd_hourly.parquet (gitignored raw data). Prints monthly ranges and bucket shares."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import time
import pandas as pd
from rnw import config
from rnw.cg import CoinGecko

start = int(pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2026-07-01T00:00Z").timestamp())
end = int(time.time())
cg, parts, t = CoinGecko(), [], start
while t < end:
    e = min(end, t + 95 * 86400)
    js = cg.coin_range("solana", t, e, "hourly")
    parts.append(pd.DataFrame(js["prices"], columns=["ts_ms", "solusd"]))
    t = e
df = pd.concat(parts).drop_duplicates("ts_ms").sort_values("ts_ms")
df["ts"] = (df.ts_ms // 1000).astype("int64"); df["fetched_at"] = end
config.RAW.mkdir(parents=True, exist_ok=True)
df[["ts", "solusd", "fetched_at"]].to_parquet(config.RAW / "solusd_hourly.parquet")
df["dt"] = pd.to_datetime(df.ts, unit="s", utc=True); df["month"] = df.dt.dt.strftime("%Y-%m")
print(df.groupby("month").solusd.agg(["min", "max", "median", "count"]).round(2).to_string())
for lab, a, b in [("Aug-Oct 2026", "2026-08-01", "2026-11-01"), ("1 Aug - now", "2026-08-01", "2100-01-01"), ("Jul 2026", "2026-07-01", "2026-08-01")]:
    s = df[(df.dt >= a) & (df.dt < b)].solusd
    print(f"{lab}: n_hours={len(s)} min={s.min():.2f} max={s.max():.2f} p05={s.quantile(.05):.2f} p95={s.quantile(.95):.2f} "
          f"share<90.5={(s < 90.5).mean():.3f} share>110.5={(s > 110.5).mean():.3f}")
print("calls:", cg.calls_this_run)
