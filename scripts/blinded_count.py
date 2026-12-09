"""Blinded count (prereg §8). Runs AFTER tag prereg-v1 only. Takes a pool list from any source
(--pools file with columns pool_address, base_mint, quote_mint, dex, pool_created_at, source [+ found_by_* flags];
default: data/derived/cohort.parquet), runs screen -> supply -> fine pulls (resumable), writes
data/derived/peaks_blind.parquet (gitignored, not opened by people), and prints COUNTS ONLY."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import argparse, json, subprocess, time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from rnw import blinded, config, pull, sources
from rnw.cg import BudgetExceeded, CoinGecko
from rnw.estimator import FINE_SCREEN_USD
from rnw.solana_rpc import SolanaRPC


def log(msg):
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z {msg}", flush=True)


ap = argparse.ArgumentParser()
ap.add_argument("--pools", default=str(config.DERIVED / "cohort.parquet"))
ap.add_argument("--limit", type=int, default=None, help="only first N pools (testing)")
args = ap.parse_args()

tags = subprocess.run(["git", "tag", "--list", "prereg-v1"], capture_output=True, text=True, cwd=config.ROOT).stdout
if "prereg-v1" not in tags:
    sys.exit("refusing to run: tag prereg-v1 not found (prereg §8: tag before the count script runs)")

pools = pd.read_parquet(args.pools) if args.pools.endswith(".parquet") else pd.read_csv(args.pools)
for c in ("found_by_trades", "found_by_megafilter"):
    if c not in pools.columns:
        pools[c] = False
base = sources.normalise(pools)
pools = base.merge(pools[["pool_address", "found_by_trades", "found_by_megafilter"]].drop_duplicates("pool_address"),
                   on="pool_address", how="left")
if args.limit:
    pools = pools.head(args.limit)
cg, rpc = CoinGecko(), SolanaRPC()
log(f"pools={len(pools)} ledger_calls={cg.total_calls()}")

# pass 1: daily screen for every pool
for i, r in enumerate(pools.itertuples(index=False)):
    try:
        pull.daily_ohlcv(cg, r.pool_address, r.base_mint, int(r.pool_created_at))
    except BudgetExceeded as e:
        log(f"STOP budget: {e}"); break
    except pull.SnapshotTooEarly as e:
        sys.exit(str(e))
    except Exception as e:  # recorded, counted below as no daily data
        log(f"daily error {r.pool_address}: {str(e)[:120]}")
    if i % 500 == 0:
        log(f"[screen] {i}/{len(pools)} ledger_calls={cg.total_calls()}")

screen = {}
for r in pools.itertuples(index=False):
    f = pull.DAY_DIR / f"{r.pool_address}.parquet"
    screen[r.pool_address] = pull.screened_peak_usd(pd.read_parquet(f)) if f.exists() else np.nan
fine = pools[pools.pool_address.map(screen) >= FINE_SCREEN_USD]
log(f"[screen] done: {len(fine)} pools screened >= $250k")

# pass 2: supply via getTokenSupply (screened >= $250k only; others are below the data floor)
sup = pull.token_supply(rpc, fine.base_mint.tolist())
sup_ui = dict(zip(sup.mint, sup.ui))
log(f"[supply] {len(sup)} mints, rpc calls={rpc.calls}")

# refresh SOLUSD to the snapshot (hourly, CoinGecko)
subprocess.run([sys.executable, str(config.ROOT / "scripts" / "fetch_solusd.py"), "2026-07-01T00:00Z"],
               check=True, capture_output=True)

# pass 3: fine pulls + peak records for all pools (fine only where screened >= $250k)
recs = []
for i, r in enumerate(pools.itertuples(index=False)):
    if not (pull.DAY_DIR / f"{r.pool_address}.parquet").exists():
        continue
    try:
        recs.append(pull.peak_record(cg, r, sup_ui.get(r.base_mint)))
    except BudgetExceeded as e:
        log(f"STOP budget: {e}"); break
    except Exception as e:
        log(f"fine error {r.pool_address}: {str(e)[:120]}")
    if i % 500 == 0:
        log(f"[fine] {i}/{len(pools)} ledger_calls={cg.total_calls()}")
peaks = pd.DataFrame(recs)
config.DERIVED.mkdir(parents=True, exist_ok=True)
peaks.to_parquet(pull.PEAKS)                       # blinded file: never opened by people before analysis

counts = blinded.blinded_counts(peaks)
counts["ledger_calls_total"] = cg.total_calls()
counts["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
blinded.assert_blind(counts)
(config.DERIVED / "blinded_counts.json").write_text(json.dumps(counts, indent=1, default=float))
print(json.dumps(counts, indent=1, default=float))
