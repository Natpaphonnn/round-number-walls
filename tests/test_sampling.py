import numpy as np
import pandas as pd

from rnw import sampling


def test_deterministic_and_uniform():
    assert sampling.u("abcpump") == sampling.u("abcpump")
    us = np.array([sampling.u(f"mint{i}pump") for i in range(20_000)])
    assert 0 <= us.min() and us.max() < 1 and abs(us.mean() - 0.5) < 0.01


def test_subsample_size_order_and_passthrough():
    pools = pd.DataFrame({"base_mint": [f"m{i}" for i in range(50_000)], "pool_created_at": np.arange(50_000)})
    out, info = sampling.subsample(pools, target=10_000)
    assert abs(info["n_sampled"] - 10_000) < 400 and info["p"] == 0.2
    assert out.sample_u.is_monotonic_increasing                       # screened in u order
    assert abs(out.pool_created_at.mean() - pools.pool_created_at.mean()) < 600   # no time bias
    small, info2 = sampling.subsample(pools.head(500), target=10_000)
    assert info2["p"] == 1.0 and len(small) == 500


def test_blinded_count_keeps_u_order():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "scripts" / "blinded_count.py").read_text()
    assert 'pools.sort_values("sample_u")' in src and "sampling.subsample(pools)" in src and "SCREEN_CAP" in src
