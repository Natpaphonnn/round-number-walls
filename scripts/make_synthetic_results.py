"""SYNTHETIC aggregates for building and testing the app before real results exist. Never shown as real:
the app labels these 'SYNTHETIC DEMO DATA'. Usage: make_synthetic_results.py [wall_strength q] [n] [B]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np  # noqa: E402
from rnw import results, robustness as rb, synthetic  # noqa: E402

if __name__ == "__main__":
    q = float(sys.argv[1]) if len(sys.argv) > 1 else 0.3
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60_000
    B = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    tok = synthetic.tokens(q, n)
    el = rb.eligible_mask(tok)
    d = tok[el]
    x = np.log(d.primary_mcap_usd.to_numpy())
    sol = d.primary_solusd.to_numpy()
    meta = {"synthetic": True, "cohort": {"source": "SYNTHETIC", "start": "2026-08-01", "end": "2026-10-31",
                                          "n_tokens": n, "snapshot_utc": "SYNTHETIC"}}
    res = results.build(x, x - np.log(sol), sol, d.creation_day.to_numpy(), meta, B=B, B_placebo=max(50, B // 2),
                        tokens=tok, B_robust=max(50, B // 2), B_scan=50)
    f = results.save(res, results.SYNTH_DIR)
    print(f, res["primary"]["verdict"], round(res["primary"]["W"], 3), res["headline"]["key"],
          "robustness:", len(res["robustness"]), "scan points:", len(res["level_scan"]["points"]))
