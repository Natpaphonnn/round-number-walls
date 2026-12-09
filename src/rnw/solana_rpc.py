"""Small Solana JSON-RPC client (public endpoint friendly: single requests, throttled, 429 backoff)."""
from __future__ import annotations

import threading
import time

import requests

from . import config

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMP_AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
PUMP_WITHDRAW_AUTHORITY = "39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg"   # Global.withdraw_authority, in every migrate
MIGRATE_DISCRIMINATOR = bytes([155, 234, 231, 146, 236, 158, 162, 30])  # sha256("global:migrate")[:8]
MIGRATE_V2_DISCRIMINATOR = bytes([187, 203, 18, 31, 206, 237, 254, 41])  # sha256("global:migrate_v2")[:8] (prereg v1.2)
MIGRATE_DISCRIMINATORS = {MIGRATE_DISCRIMINATOR: "migrate", MIGRATE_V2_DISCRIMINATOR: "migrate_v2"}
WSOL = "So11111111111111111111111111111111111111112"


class SolanaRPC:
    """Thread-safe, throttled JSON-RPC client. The endpoint URL (which may embed an API key) is never
    included in logs, reprs or exception messages."""

    def __init__(self, url: str | None = None, rps: float | None = None):
        if url is None:
            url, rps_default, self.keyed = config.solana_rpc()
            rps = rps or rps_default
        else:
            self.keyed = False
        self._url, self.min_gap, self._last = url, 1.0 / (rps or config.PUBLIC_RPC_RPS), 0.0
        self.base_gap, self._ok_streak = self.min_gap, 0
        self.by_method: dict[str, int] = {}
        self.s = requests.Session()
        self.calls = 0
        self.n_429 = 0
        self._lock = threading.Lock()

    def __repr__(self):
        return f"SolanaRPC(keyed={self.keyed}, calls={self.calls})"

    def _throttle(self):
        with self._lock:
            gap = self.min_gap - (time.monotonic() - self._last)
            if gap > 0:
                time.sleep(gap)
            self._last = time.monotonic()
            self.calls += 1

    def _on_429(self):
        with self._lock:
            self.n_429 += 1
            self._ok_streak = 0
            self.min_gap = min(2.0, max(self.min_gap * 1.5, self.base_gap * 1.5))   # adaptive: slow down on 429

    def _on_ok(self):
        with self._lock:
            self._ok_streak += 1
            if self._ok_streak >= 20 and self.min_gap > self.base_gap:
                self.min_gap = max(self.base_gap, self.min_gap * 0.8)   # recover: 2.0s -> base in ~250 OK calls
                self._ok_streak = 0

    def call(self, method, params, retries=20, offline_wait_s=8 * 3600):
        """Retries 429/RPC errors up to `retries`; transport errors (network down) wait up to `offline_wait_s`
        without using up retries, so a local outage pauses the run instead of failing days."""
        attempt, offline_since = 0, None
        while True:
            self._throttle()
            with self._lock:
                self.by_method[method] = self.by_method.get(method, 0) + 1   # every HTTP request (incl. retries)
            try:
                r = self.s.post(self._url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=60)
                j = r.json() if r.status_code != 429 else {"error": {"code": 429}}
            except requests.RequestException as e:
                j = {"error": {"code": f"transport:{type(e).__name__}"}}   # network; no URL in the message
            except ValueError:
                j = {"error": {"code": "badjson"}}                          # e.g. HTML error page: normal retry
            if "error" not in j:
                self._on_ok()
                return j["result"]
            if str(j["error"].get("code", "")).startswith("transport:"):
                offline_since = offline_since or time.monotonic()
                if time.monotonic() - offline_since < offline_wait_s:
                    time.sleep(30)
                    continue
            else:
                offline_since = None
            is429 = j["error"].get("code") in (429, -32429) or "Too many" in str(j["error"].get("message", ""))
            if is429:
                self._on_429()
            permanent = isinstance(j["error"].get("code"), int) and not is429 and attempt >= 2
            if attempt == retries or permanent:     # e.g. method/archival not available on this plan
                raise RuntimeError(f"RPC {method} failed: code={j['error'].get('code')} msg={str(j['error'].get('message',''))[:120]}")
            time.sleep(min(60, 2 * 1.4 ** attempt) if is429 else min(30, 1.5 ** attempt))
            attempt += 1

    def token_supply(self, mint) -> tuple[int, int, float]:
        v = self.call("getTokenSupply", [mint])["value"]
        return int(v["amount"]), int(v["decimals"]), float(v["uiAmountString"])

    def block_time(self, slot):
        return self.call("getBlockTime", [slot])

    def slot(self):
        return self.call("getSlot", [])

    def first_signature_in_block(self, slot):
        b = self.call("getBlock", [slot, {"transactionDetails": "signatures", "rewards": False,
                                          "maxSupportedTransactionVersion": 1}])
        return b["signatures"][0] if b and b.get("signatures") else None

    def signatures(self, address, before=None, until=None, limit=1000):
        p = {"limit": limit}
        if before:
            p["before"] = before
        if until:
            p["until"] = until
        return self.call("getSignaturesForAddress", [address, p])

    def transaction(self, sig):
        return self.call("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 1}])
