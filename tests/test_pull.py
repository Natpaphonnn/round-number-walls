"""Network-free end-to-end test of the screen + fine-pull path with a fake CoinGecko client."""
import types

import numpy as np
import pandas as pd
import pytest

from rnw import pull

DAY, HOUR = 86_400, 3_600
T0 = 1_786_000_000 - (1_786_000_000 % DAY)


class FakeCG:
    """Price path: rises to a 1-trade wick at day 2 hour 5 (high 2e-3, tiny volume); best traded minute close
    1.2e-3 in day 2 hour 7; then decays. Daily candles are consistent with hourly, hourly with minutes."""

    def __init__(self):
        self.calls = []
        mins = []
        for d in range(6):
            for h in range(24):
                for m in range(60):
                    t = T0 + d * DAY + h * HOUR + m * 60
                    base = 1e-4 * (1 + 5 * np.exp(-abs((t - (T0 + 2 * DAY + 7 * HOUR)) / (6 * HOUR))))
                    mins.append([t, base, base * 1.01, base * 0.99, base, 1_000.0])
        self.m = pd.DataFrame(mins, columns=["ts", "o", "h", "l", "c", "v"])
        wick = T0 + 2 * DAY + 5 * HOUR + 30 * 60
        self.m.loc[self.m.ts == wick, ["h", "c", "v"]] = [2e-3, 2e-3, 50.0]     # fails $500 floor
        best = T0 + 2 * DAY + 7 * HOUR + 10 * 60
        self.m.loc[self.m.ts == best, ["h", "c"]] = [1.25e-3, 1.2e-3]

    def _agg(self, step):
        g = self.m.assign(k=(self.m.ts // step) * step).groupby("k")
        return pd.DataFrame({"ts": g.ts.min() // step * step, "o": g.o.first(), "h": g.h.max(), "l": g.l.min(),
                             "c": g.c.last(), "v": g.v.sum()}).reset_index(drop=True)

    def pool_ohlcv(self, pool, tf, *, token, before=None, limit=1000, aggregate=1, network="solana"):
        self.calls.append(tf)
        df = {"day": self._agg(DAY), "hour": self._agg(HOUR), "minute": self.m}[tf]
        if before is not None:
            df = df[df.ts <= before]
        return df.sort_values("ts").tail(limit).values.tolist()


@pytest.fixture
def tmp_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(pull, "DAY_DIR", tmp_path / "day")
    monkeypatch.setattr(pull, "FINE_DIR", tmp_path / "fine")
    monkeypatch.setattr(pull, "SNAPSHOT_NOT_BEFORE", 0)
    sol = tmp_path / "sol.parquet"
    pd.DataFrame({"ts": np.arange(T0 - DAY, T0 + 30 * DAY, HOUR), "solusd": 100.0, "fetched_at": 0}).to_parquet(sol)
    monkeypatch.setattr(pull, "SOLUSD", sol)
    return tmp_path


def test_peak_record_end_to_end(tmp_dirs):
    cg = FakeCG()
    row = types.SimpleNamespace(pool_address="POOL", base_mint="MINTpump", pool_created_at=T0,
                                found_by_trades=True, found_by_megafilter=False)
    rec = pull.peak_record(cg, row, 1e9)
    assert rec["fine_pulled"]                                   # screen 2e-3 * 1e9 = $2M >= $250k
    assert rec["primary_price"] == pytest.approx(1.2e-3)        # wick minute (vol $50) rejected
    assert rec["primary_mcap_usd"] == pytest.approx(1.2e6)
    assert rec["hh_price"] == pytest.approx(2e-3)               # hourly-high peak keeps the wick (robustness)
    assert rec["primary_solusd"] == 100.0 and not rec["capped"]
    assert cg.calls.count("day") == 1
    n_calls = len(cg.calls)
    rec2 = pull.peak_record(cg, row, 1e9)                       # fully cached second time
    assert len(cg.calls) == n_calls and rec2["primary_price"] == rec["primary_price"]


def test_snapshot_guard(tmp_dirs, monkeypatch):
    monkeypatch.setattr(pull, "SNAPSHOT_NOT_BEFORE", 4_000_000_000)
    with pytest.raises(pull.SnapshotTooEarly):
        pull.daily_ohlcv(FakeCG(), "P2", "M", T0)


def test_env_parser_variants(tmp_path, monkeypatch):
    from rnw import config
    monkeypatch.setattr(config, "ROOT", tmp_path)
    for line in ['X=https://a/b?k=1', 'export X = "https://a/b?k=1"', "X='https://a/b?k=1'\r", '﻿X=https://a/b?k=1 # c']:
        (tmp_path / ".env").write_text(line + "\n", encoding="utf-8")
        assert config._env_file_value("X") == "https://a/b?k=1", line
    (tmp_path / ".env").write_text("X=\n")
    assert config._env_file_value("X") is None
    (tmp_path / ".env").write_text("X=\nY=1\nX=https://late\n")
    assert config._env_file_value("X") == "https://late"
