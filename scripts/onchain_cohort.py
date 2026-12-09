"""Primary cohort (prereg v1.1): every pump.fun->PumpSwap migration with block time in the window, from the
pump `migrate` instructions found via the migration account 39azUY... (Global.withdraw_authority).
Resumable per UTC day (data/raw/onchain_migrations/YYYY-MM-DD.parquet + .json stats). Solana RPC only.
The RPC endpoint comes from SOLANA_RPC_URL in .env if present (re-read every day; never printed), else public RPC."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import argparse, json, time, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd

from rnw import config, sources
from rnw.solana_rpc import SolanaRPC

OUT = config.RAW / "onchain_migrations"
COHORT_FILE = config.DERIVED / "cohort_onchain.parquet"


def log(msg):
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z {msg}", flush=True)


ap = argparse.ArgumentParser()
ap.add_argument("--start", default="2026-08-01")
ap.add_argument("--end", default="2026-11-01", help="exclusive")
ap.add_argument("--workers", type=int, default=2)
args = ap.parse_args()
days = pd.date_range(args.start, args.end, freq="D", inclusive="left", tz="UTC")
OUT.mkdir(parents=True, exist_ok=True)

state = {"rpc": None, "keyed": None}
lock = threading.Lock()


def client():
    """Shared client; swapped (once) if a keyed endpoint appears in .env mid-run."""
    with lock:
        _, _, keyed = config.solana_rpc()
        if state["rpc"] is None or keyed != state["keyed"]:
            state["rpc"], state["keyed"] = SolanaRPC(), keyed
            log(f"RPC client: keyed={keyed} max_rps={1/state['rpc'].min_gap:.0f}")
        return state["rpc"]


def do_day(d):
    f, fj = OUT / f"{d:%Y-%m-%d}.parquet", OUT / f"{d:%Y-%m-%d}.json"
    if f.exists() and fj.exists():
        return json.loads(fj.read_text())
    t0 = int(d.timestamp()); t1 = t0 + 86400
    rpc = client(); c0 = rpc.calls; st = {}
    for attempt in range(3):
        try:
            df = sources.onchain_migrations(rpc, t0, t1, stats=st)
            break
        except RuntimeError as e:
            log(f"{d:%Y-%m-%d} attempt {attempt+1} failed: {str(e)[:100]}"); time.sleep(30); rpc = client()
    else:
        return {"day": f"{d:%Y-%m-%d}", "error": True}
    df["fetched_at"] = int(time.time())
    df.to_parquet(f)
    st.update(day=f"{d:%Y-%m-%d}", migrations=len(df), rpc_calls_approx=rpc.calls - c0, keyed=state["keyed"])
    fj.write_text(json.dumps(st))
    log(f"{d:%Y-%m-%d} migrations={len(df)} sigs={st['sigs_scanned']} tx={st['tx_fetched']} rpc_calls~{st['rpc_calls_approx']} 429s_total={rpc.n_429} gap={rpc.min_gap:.2f}s")
    return st


log(f"days={len(days)} workers={args.workers}")
with ThreadPoolExecutor(args.workers) as ex:
    res = list(ex.map(do_day, days))
bad = [r["day"] for r in res if r.get("error")]
parts = [pd.read_parquet(OUT / f"{d:%Y-%m-%d}.parquet") for d in days if (OUT / f"{d:%Y-%m-%d}.parquet").exists()]
coh = pd.concat(parts, ignore_index=True).sort_values("pool_created_at").drop_duplicates("pool_address")
coh = coh.drop_duplicates("base_mint", keep="first")
coh["creation_day"] = (coh.pool_created_at // 86400).astype("int64")
config.DERIVED.mkdir(parents=True, exist_ok=True)
coh.to_parquet(COHORT_FILE)
coh["month"] = pd.to_datetime(coh.pool_created_at, unit="s", utc=True).dt.strftime("%Y-%m")
log(f"DONE complete={not bad} missing_days={bad} migrations={len(coh)} by_month={coh.month.value_counts().sort_index().to_dict()} "
    f"rpc_calls~{sum(r.get('rpc_calls_approx', 0) for r in res)}")
