"""Small Solana JSON-RPC client (public endpoint friendly: single requests, throttled, 429 backoff)."""
from __future__ import annotations

import time

import requests

from . import config

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMP_AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
PUMP_WITHDRAW_AUTHORITY = "39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg"   # Global.withdraw_authority, in every migrate
MIGRATE_DISCRIMINATOR = bytes([155, 234, 231, 146, 236, 158, 162, 30])  # sha256("global:migrate")[:8]
WSOL = "So11111111111111111111111111111111111111112"


class SolanaRPC:
    def __init__(self, url: str = config.SOLANA_RPC, rps: float = config.RPC_RPS):
        self.url, self.min_gap, self._last = url, 1.0 / rps, 0.0
        self.s = requests.Session()
        self.calls = 0

    def call(self, method, params, retries=8):
        for attempt in range(retries + 1):
            gap = self.min_gap - (time.monotonic() - self._last)
            if gap > 0:
                time.sleep(gap)
            self._last = time.monotonic()
            self.calls += 1
            try:
                r = self.s.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=60)
                j = r.json()
            except (requests.RequestException, ValueError):
                j = {"error": {"code": "transport"}}
            if "error" not in j:
                return j["result"]
            if attempt == retries:
                raise RuntimeError(f"RPC {method} failed: {j['error']}")
            time.sleep(min(30, 1.5 ** attempt))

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
