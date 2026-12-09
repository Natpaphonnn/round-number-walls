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
PARSER = "v1.2"   # migrate + migrate_v2 (prereg v1.2); day files from older parsers are redone
COHORT_FILE = config.DERIVED / "cohort_onchain.parquet"


def log(msg):
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z {msg}", flush=True)


ap = argparse.ArgumentParser()
ap.add_argument("--start", default="2026-08-01")
ap.add_argument("--end", default="2026-11-01", help="exclusive")
ap.add_argument("--workers", type=int, default=4, help="all workers share ONE rate limiter (<= 8 req/s keyed, 4 public)")
ap.add_argument("--keyed-credit-cap", type=int, default=500_000, help="stop using the keyed endpoint past this (free plan: 1M/month)")
args = ap.parse_args()
days = pd.date_range(args.start, args.end, freq="D", inclusive="left", tz="UTC")
OUT.mkdir(parents=True, exist_ok=True)

state = {"rpc": None, "keyed": None, "force_public": False, "keyed_fail_days": 0}
lock = threading.Lock()
LEDGER = config.META / "rpc_credit_ledger.json"   # cumulative keyed-endpoint requests (1 credit each on Helius)
led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"keyed_requests_total": 0, "by_method": {}, "public_requests_total": 0}
seen = {}   # id(client) -> by_method already booked


def book():
    """Add each client's new requests to the persistent ledger (keyed vs public)."""
    with lock:
        for c in [state["rpc"]] + state.get("old", []):
            if c is None:
                continue
            prev = seen.setdefault(id(c), {})
            for m, n in list(c.by_method.items()):
                d = n - prev.get(m, 0)
                if d:
                    if c.keyed:
                        led["keyed_requests_total"] += d
                        led["by_method"][m] = led["by_method"].get(m, 0) + d
                    else:
                        led["public_requests_total"] += d
                    prev[m] = n
        led["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        led["est_helius_credits"] = led["keyed_requests_total"]   # getSignaturesForAddress/getTransaction/getBlock = 1 credit
        config.META.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps(led, indent=1))


def client():
    """Shared client (one limiter for all workers); switches to the keyed endpoint when SOLANA_RPC_URL appears
    in .env, and back to public if the keyed endpoint keeps failing or the credit cap is reached."""
    with lock:
        _, _, keyed = config.solana_rpc()
        if led["keyed_requests_total"] >= args.keyed_credit_cap and not state["force_public"]:
            state["force_public"] = True
            log(f"keyed credit cap {args.keyed_credit_cap:,} reached: public RPC from here")
        want_keyed = keyed and not state["force_public"]
        if state["rpc"] is None or want_keyed != state["keyed"]:
            if state["rpc"] is not None:
                state.setdefault("old", []).append(state["rpc"])
            state["rpc"] = SolanaRPC() if want_keyed else SolanaRPC(url=config.PUBLIC_RPC, rps=config.PUBLIC_RPC_RPS)
            state["keyed"] = want_keyed
            log(f"RPC client: keyed={want_keyed} max_rps={1/state['rpc'].min_gap:.0f} (shared by all workers)")
        return state["rpc"]


def do_day(d):
    f, fj = OUT / f"{d:%Y-%m-%d}.parquet", OUT / f"{d:%Y-%m-%d}.json"
    if f.exists() and fj.exists() and json.loads(fj.read_text()).get("parser") == PARSER:
        return json.loads(fj.read_text())
    t0 = int(d.timestamp()); t1 = t0 + 86400
    rpc = client(); c0 = rpc.calls; st = {}
    for attempt in range(3):
        try:
            df = sources.onchain_migrations(rpc, t0, t1, stats=st)
            break
        except RuntimeError as e:
            log(f"{d:%Y-%m-%d} attempt {attempt+1} failed (keyed={rpc.keyed}): {str(e)[:100]}")
            if rpc.keyed and "429" not in str(e) and "transport" not in str(e):   # network outages don't count
                with lock:
                    state["keyed_fail_days"] += 1
                    if state["keyed_fail_days"] >= 3 and not state["force_public"]:
                        state["force_public"] = True
                        log("keyed endpoint keeps failing (e.g. no archival access on this plan): public RPC from here")
            time.sleep(30); rpc = client()
    else:
        return {"day": f"{d:%Y-%m-%d}", "error": True}
    df["fetched_at"] = int(time.time())
    df.to_parquet(f)
    st.update(parser=PARSER, n_migrate_v1=int((df.source == "onchain_migrate").sum()) if len(df) else 0,
              n_migrate_v2=int((df.source == "onchain_migrate_v2").sum()) if len(df) else 0)
    st.update(day=f"{d:%Y-%m-%d}", migrations=len(df), rpc_calls_approx=rpc.calls - c0, keyed=state["keyed"])
    fj.write_text(json.dumps(st))
    book()
    with lock:
        prog["done"] += 1
        el = time.time() - prog["t0"]
        left = prog["todo"] - prog["done"]
        eta = datetime.fromtimestamp(time.time() + el / prog["done"] * left, timezone.utc) if left else datetime.now(timezone.utc)
    log(f"progress {prog['done']}/{prog['todo']} days this run, ETA {eta:%d %b %H:%M} UTC; keyed requests (≈Helius credits) "
        f"total={led['keyed_requests_total']:,} public={led['public_requests_total']:,}")
    log(f"{d:%Y-%m-%d} migrations={len(df)} sigs={st['sigs_scanned']} tx={st['tx_fetched']} rpc_calls~{st['rpc_calls_approx']} 429s_total={rpc.n_429} gap={rpc.min_gap:.2f}s")
    return st


def heartbeat():
    """Every 60 s: request rate, 429s and current gap, so a slow run is visible before a day completes."""
    last = 0
    while True:
        time.sleep(60)
        c = state["rpc"]
        if c is None:
            continue
        book()
        n = c.calls
        log(f"heartbeat keyed={c.keyed} req/min={n - last} 429s={c.n_429} gap={c.min_gap:.3f}s days_done={prog['done']}/{prog['todo']} "
            f"keyed_requests_total={led['keyed_requests_total']:,}")
        last = n


def done(d):
    fj = OUT / f"{d:%Y-%m-%d}.json"
    return (OUT / f"{d:%Y-%m-%d}.parquet").exists() and fj.exists() and json.loads(fj.read_text()).get("parser") == PARSER


todo = [d for d in days if not done(d)]
prog = {"done": 0, "todo": len(todo), "t0": time.time()}
threading.Thread(target=heartbeat, daemon=True).start()
log(f"days={len(days)} already_done={len(days) - len(todo)} to_do={len(todo)} workers={args.workers}")
with ThreadPoolExecutor(args.workers) as ex:
    res = list(ex.map(do_day, days))
book()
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
