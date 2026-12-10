"""ANALYSIS STEP (prereg §6–§7). Reads data/derived/peaks_blind.parquet, runs the pre-registered estimator and
writes results/aggregates.json (derived aggregates only: bin counts, fitted curves, ratios, CIs; no per-token data).
Run only after the blinded count has finished and been reported. Not run on 9 Dec."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rnw import blinded, config, pull, results  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--B", type=int, default=2000)
a = ap.parse_args()
counts_f = config.DERIVED / "blinded_counts.json"
if not counts_f.exists():
    sys.exit("blinded_counts.json missing: finish and report the blinded count first")
counts = json.loads(counts_f.read_text())
peaks = pd.read_parquet(pull.PEAKS)
fp = peaks[peaks.fine_pulled.astype(bool)]
el = blinded.eligible(fp)
d = fp[el]
x_usd = np.log(d.primary_mcap_usd.to_numpy(float))
sol = d.primary_solusd.to_numpy(float)
x_sol = x_usd - np.log(sol)
created = pd.to_datetime(peaks.pool_created_at, unit="s", utc=True)
snap = pd.to_datetime(int(peaks.snapshot_ts.median()), unit="s", utc=True)
cov = counts.get("coverage_vs_onchain_screened_0.5T_2T_at_1M")
cov_text = (f"of the on-chain graduates whose screened peak fell in $500k–$2M, the trade-sampling + screener lists "
            f"found {cov['share_found_by_union']:.0%} (trades {cov['share_found_by_trades']:.0%}, screener "
            f"{cov['share_found_by_megafilter']:.0%}; n = {cov['n_onchain']:,})." if cov else
            "the on-chain list was not complete in time, so the cohort is the v1 union of trade sampling and the "
            "screener; its coverage is estimated with the two-list (Chapman) method in notes/STATUS.md.")
meta = {"synthetic": False, "cohort": {
    "source": counts.get("cohort_source", "unknown"), "start": f"{created.min():%d %b %Y}", "end": f"{created.max():%d %b %Y}",
    "n_pools": int(len(peaks)), "snapshot_utc": f"{snap:%d %b %Y %H:%M} UTC", "coverage_text": cov_text,
    "cg_calls": sum(1 for _ in open(config.META / "cg_call_ledger.jsonl")),
    "exclusions": {k: v for k, v in counts.items() if k.startswith("n_")}}}
res = results.build(x_usd, x_sol, sol, d.creation_day.to_numpy(), meta, B=a.B,
                    tokens=fp, B_robust=a.B, B_scan=max(500, a.B // 4))   # prereg v1.4: §9, §5.6, §5.7, checks, scan
res["built_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
f = results.save(res, results.RESULTS_DIR)
print(f"wrote {f}")
