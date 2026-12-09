"""SYNTHETIC aggregates for building and testing the app before real results exist. Never shown as real:
the app labels these 'SYNTHETIC DEMO DATA'. Usage: make_synthetic_results.py [wall_strength q] [n] [B]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from rnw import results


def synth(q=0.3, n=60_000, seed=1):
    rng = np.random.default_rng(seed)
    x = np.log(250_000) + rng.exponential(1.0, n)
    lnT, side = np.log(1e6), 0.10
    above = np.flatnonzero((x >= lnT) & (x < lnT + side))
    mv = above[rng.random(len(above)) < q]
    x[mv] = lnT - side * rng.random(len(mv))
    sol = rng.uniform(54, 124, n)
    days = rng.integers(0, 92, n)
    return x, x - np.log(sol), sol, days


if __name__ == "__main__":
    q = float(sys.argv[1]) if len(sys.argv) > 1 else 0.3
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60_000
    B = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    x, xs, sol, days = synth(q, n)
    meta = {"synthetic": True, "cohort": {"source": "SYNTHETIC", "start": "2026-08-01", "end": "2026-10-31",
                                          "n_tokens": n, "snapshot_utc": "SYNTHETIC"}}
    res = results.build(x, xs, sol, days, meta, B=B, B_placebo=max(50, B // 2))
    f = results.save(res, results.SYNTH_DIR)
    print(f, res["primary"]["verdict"], round(res["primary"]["W"], 3), res["headline"]["key"])
