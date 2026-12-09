"""Blinded count (prereg §8). Runs AFTER tag prereg-v1 only. Takes a pool list from any source
(--pools file with columns pool_address, base_mint, quote_mint, dex, pool_created_at, source [+ found_by_* flags];
default: data/derived/cohort.parquet), runs screen -> supply -> fine pulls (resumable), writes
data/derived/peaks_blind.parquet (gitignored, not opened by people), and prints COUNTS ONLY."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import argparse
import json, subprocess, time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from rnw import blinded, config, pull, sources
from rnw import sampling, schedule
from rnw.cg import BudgetExceeded, CoinGecko
from rnw.estimator import FINE_SCREEN_USD
from rnw.solana_rpc import SolanaRPC


def log(msg):
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z {msg}", flush=True)


ap = argparse.ArgumentParser()
ap.add_argument("--pools", default="auto",
                help="'auto' = Amendment v1.1 rule (on-chain list if complete, else v1 union), or a pool-list file")
ap.add_argument("--cohort", choices=["auto", "onchain", "union"], default="auto",
                help="set by scripts/wait_and_run_blinded.py from the prereg v1.3 start rule; 'auto' = on-chain if complete")
ap.add_argument("--limit", type=int, default=None, help="only first N pools (testing)")
args = ap.parse_args()

tags = subprocess.run(["git", "tag", "--list", "prereg-v1"], capture_output=True, text=True, cwd=config.ROOT).stdout
if "prereg-v1" not in tags:
    sys.exit("refusing to run: tag prereg-v1 not found (prereg §8: tag before the count script runs)")

def onchain_complete():
    d = config.RAW / "onchain_migrations"
    missing = schedule.missing_days(d)
    return not missing, missing, schedule.DAYS, d


cohort_source = args.pools
sampling_info = None
if args.pools == "auto":
    ok, missing, days, d = onchain_complete()
    if args.cohort == "onchain" and not ok:
        sys.exit(f"--cohort onchain but {len(missing)} on-chain day file(s) missing")
    if args.cohort == "union":
        ok = False      # v1.3: the waiter reached 10 Dec 12:00 UTC with the on-chain list incomplete
    union = pd.read_parquet(config.DERIVED / "cohort.parquet") if (config.DERIVED / "cohort.parquet").exists() else None
    if ok:
        pools = pd.concat([pd.read_parquet(d / f"{x:%Y-%m-%d}.parquet") for x in days], ignore_index=True)
        pools = pools.sort_values("pool_created_at").drop_duplicates("pool_address").drop_duplicates("base_mint")
        pools["in_onchain_list"] = True
        if union is not None:
            fa = union.groupby("base_mint")[["found_by_trades", "found_by_megafilter"]].any()
            pools = pools.merge(fa, left_on="base_mint", right_index=True, how="left")
        pools, sampling_info = sampling.subsample(pools)       # prereg v1.2 A4
        cohort_source = (f"onchain_migrations (v1.1 primary, v1.2 parser), hash subsample p={sampling_info['p']:.4f}: "
                         f"{sampling_info['n_sampled']:,} of {sampling_info['n_graduates']:,} graduates")
    else:
        if union is None:
            sys.exit("no cohort available: on-chain list incomplete and union cohort missing")
        pools = union.copy()
        cohort_source = (f"v1 union FALLBACK (prereg v1.3: on-chain list incomplete at the 10 Dec 12:00 UTC deadline; "
                         f"{len(missing)} day(s) missing)")
else:
    pools = pd.read_parquet(args.pools) if args.pools.endswith(".parquet") else pd.read_csv(args.pools)
log(f"cohort_source = {cohort_source}")
for c in ("found_by_trades", "found_by_megafilter"):
    if c not in pools.columns:
        pools[c] = False
    pools[c] = pools[c].fillna(False).astype(bool)
if "in_onchain_list" not in pools.columns:
    pools["in_onchain_list"] = False
base = sources.normalise(pools)
keep = ["pool_address", "found_by_trades", "found_by_megafilter", "in_onchain_list"] + (["sample_u"] if "sample_u" in pools else [])
pools = base.merge(pools[keep].drop_duplicates("pool_address"), on="pool_address", how="left")
if "sample_u" in pools:                       # v1.2 A4: screen in increasing u (uniform even if a cap binds)
    pools = pools.sort_values("sample_u").reset_index(drop=True)
if args.limit:
    pools = pools.head(args.limit)
cg, rpc = CoinGecko(), SolanaRPC()
log(f"pools={len(pools)} ledger_calls={cg.total_calls()}")

# pass 1: daily screen for every pool (on-chain cohort: in increasing sample_u; hard cap on screen calls, v1.2 A4)
screen_start = cg.total_calls()
for i, r in enumerate(pools.itertuples(index=False)):
    if sampling_info is not None and cg.total_calls() - screen_start >= sampling.SCREEN_CAP:
        log(f"STOP screen cap {sampling.SCREEN_CAP:,} at pool {i}"); pools = pools.iloc[:i]; break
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
counts["cohort_source"] = cohort_source
counts["sampling"] = sampling_info
counts["ledger_calls_total"] = cg.total_calls()
counts["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
blinded.assert_blind(counts)
(config.DERIVED / "blinded_counts.json").write_text(json.dumps(counts, indent=1, default=float))
print(json.dumps(counts, indent=1, default=float))
