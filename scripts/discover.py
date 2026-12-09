"""Run cohort discovery (lists A and B) and build the union cohort. Resumable. No prices, no peaks."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from datetime import datetime, timezone
from rnw import discovery
from rnw.cg import CoinGecko


def log(msg):
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z {msg}", flush=True)


cg = CoinGecko()
log(f"start; ledger calls so far={cg.total_calls()}")
discovery.run_megafilter(cg, log)
discovery.run_trade_sampling(cg, log)
coh = discovery.build_cohort()
log(f"cohort tokens={len(coh)} by_trades={int(coh.found_by_trades.sum())} by_megafilter={int(coh.found_by_megafilter.sum())} "
    f"both={int((coh.found_by_trades & coh.found_by_megafilter).sum())} calls_total={cg.total_calls()}")
