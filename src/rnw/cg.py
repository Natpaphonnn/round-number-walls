"""Minimal CoinGecko Pro client: throttled (<=180 RPM), retried, budget-ledgered. Never exposes the key."""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from datetime import datetime, timezone

import requests

from . import config


class BudgetExceeded(RuntimeError):
    pass


class RateLimiter:
    def __init__(self, per_minute: float):
        self.per_minute = per_minute
        self.calls: deque[float] = deque()
        self.lock = threading.Lock()

    def wait(self):
        with self.lock:
            while True:
                now = time.monotonic()
                while self.calls and now - self.calls[0] >= 60:
                    self.calls.popleft()
                if len(self.calls) < self.per_minute:
                    self.calls.append(now)
                    return
                time.sleep(60 - (now - self.calls[0]) + 0.01)


class CoinGecko:
    def __init__(self, key: str | None = None, rpm: float = config.CG_RPM, budget: int = config.CG_BUDGET,
                 ledger_path=None, session: requests.Session | None = None):
        key = key or config.coingecko_key()
        if not key:
            raise RuntimeError("COINGECKO_API_KEY missing (set it in .env or the environment)")
        self._s = session or requests.Session()
        self._s.headers.update({"x-cg-pro-api-key": key, "accept": "application/json"})
        self._rl = RateLimiter(rpm)
        self.budget = budget
        self.ledger_path = ledger_path or (config.META / "cg_call_ledger.jsonl")
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.calls_this_run = 0

    def __repr__(self):
        return f"CoinGecko(calls_this_run={self.calls_this_run})"   # never include headers

    def total_calls(self) -> int:
        if not self.ledger_path.exists():
            return 0
        with open(self.ledger_path) as f:
            return sum(1 for _ in f)

    def get(self, path: str, params: dict | None = None, retries: int = 5):
        if self.total_calls() >= self.budget:
            raise BudgetExceeded(f"project budget of {self.budget} calls reached")
        url = config.CG_BASE + path
        for attempt in range(retries + 1):
            self._rl.wait()
            try:
                r = self._s.get(url, params=params, timeout=30)
                status = r.status_code
            except requests.RequestException as e:   # message contains URL only, never headers
                status, r = f"exc:{type(e).__name__}", None
            self.calls_this_run += 1
            with open(self.ledger_path, "a") as f:   # every request counts toward the limit (docs)
                f.write(json.dumps({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "path": path.split("?")[0], "status": status}) + "\n")
            if r is not None and status == 200:
                return r.json()
            if r is not None and status in (400, 401, 403, 404, 422):
                raise requests.HTTPError(f"{status} for {path}: {r.text[:200]}")
            time.sleep(min(60, 2 ** attempt * 2))
        raise RuntimeError(f"giving up on {path} after {retries + 1} attempts (last status {status})")

    # --- endpoints used (verified against docs 9 Dec 2026) ---
    def megafilter(self, **params):
        return self.get("/onchain/pools/megafilter", params)

    def pools_multi(self, addrs, network="solana", include="base_token,quote_token,dex"):
        return self.get(f"/onchain/networks/{network}/pools/multi/{','.join(addrs)}", {"include": include})

    def pool_ohlcv(self, pool, timeframe, *, token, before=None, limit=1000, aggregate=1, network="solana"):
        p = {"aggregate": aggregate, "limit": limit, "currency": "usd", "token": token}
        if before is not None:
            p["before_timestamp"] = int(before)
        j = self.get(f"/onchain/networks/{network}/pools/{pool}/ohlcv/{timeframe}", p)
        return j["data"]["attributes"]["ohlcv_list"]

    def coin_range(self, coin_id, t_from, t_to, interval="hourly"):
        return self.get(f"/coins/{coin_id}/market_chart/range",
                        {"vs_currency": "usd", "from": int(t_from), "to": int(t_to), "interval": interval})

    def key_usage(self):
        return self.get("/key")
