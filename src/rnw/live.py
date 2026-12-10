"""Live features for the app (prereg §10). Key from st.secrets / env only; every call is capped and cached by
the caller; any failure returns None so the app can fall back to static results."""
from __future__ import annotations

import threading
from datetime import datetime, timezone

import requests

BASE = "https://pro-api.coingecko.com/api/v3"
WALLS = {"$500k": 500_000.0, "$1M": 1_000_000.0, "$5M": 5_000_000.0, "$10M": 10_000_000.0}
NEAR = 0.10              # within 10% below a wall
MAX_ROWS_PER_WALL = 20   # one megafilter page per wall
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
DAILY_CAP = 2_000        # outbound live calls (CoinGecko + RPC) per UTC day, process-wide (prereg v1.4 ops)

_lock = threading.Lock()
_usage = {"day": None, "n": 0}


def _take(n: int = 1, now: datetime | None = None) -> bool:
    """Reserve n live calls from today's process-wide budget; False once the daily cap would be exceeded."""
    day = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    with _lock:
        if _usage["day"] != day:
            _usage["day"], _usage["n"] = day, 0
        if _usage["n"] + n > DAILY_CAP:
            return False
        _usage["n"] += n
        return True


def calls_today() -> int:
    return _usage["n"] if _usage["day"] == datetime.now(timezone.utc).strftime("%Y-%m-%d") else 0


def get_key(secrets=None, environ=None) -> str | None:
    """st.secrets first, then environment. Never raises (missing secrets file is fine)."""
    try:
        if secrets is not None and "COINGECKO_API_KEY" in secrets:
            k = str(secrets["COINGECKO_API_KEY"]).strip()
            if k:
                return k
    except Exception:
        pass
    if environ is not None:
        k = (environ.get("COINGECKO_API_KEY") or "").strip()
        return k or None
    return None


def _get(key, path, params, timeout=15):
    if not _take():
        return None                       # daily cap reached: callers fall back to static results
    r = requests.get(BASE + path, params=params, headers={"x-cg-pro-api-key": key}, timeout=timeout)
    if r.status_code != 200:
        return None
    return r.json()


def near_wall(key: str) -> list[dict] | None:
    """PumpSwap pools whose FDV (price x total supply) is within 10% below each wall. 4 calls max."""
    if not key:
        return None
    rows = []
    try:
        for name, T in WALLS.items():
            js = _get(key, "/onchain/pools/megafilter", {
                "networks": "solana", "dexes": "pumpswap", "fdv_usd_min": round(T * (1 - NEAR)),
                "fdv_usd_max": round(T), "sort": "h24_volume_usd_desc", "page": 1, "include": "base_token"})
            if js is None:
                return None
            names = {d["id"]: d["attributes"] for d in js.get("included", [])}
            for d in js.get("data", [])[:MAX_ROWS_PER_WALL]:
                a = d["attributes"]
                bt = (d.get("relationships", {}).get("base_token", {}).get("data") or {}).get("id")
                fdv = float(a.get("fdv_usd") or 0)
                rows.append({"wall": name, "token": names.get(bt, {}).get("symbol") or a.get("name"),
                             "pool": a.get("address"), "fdv_usd": fdv, "gap_to_wall_pct": 100 * (T / fdv - 1) if fdv else None,
                             "vol_24h_usd": float((a.get("volume_usd") or {}).get("h24") or 0)})
    except (requests.RequestException, ValueError, KeyError):
        return None
    return rows


def token_supply_rpc(mint: str, rpc_url: str = PUBLIC_RPC) -> float | None:
    if not _take():
        return None
    try:
        r = requests.post(rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": "getTokenSupply", "params": [mint]},
                          timeout=15).json()
        return float(r["result"]["value"]["uiAmountString"])
    except Exception:
        return None


def check_token(key: str, mint: str) -> dict | None:
    """Current price from CoinGecko onchain token data; market cap = price x on-chain supply (Solana RPC)."""
    if not key or not mint or not (32 <= len(mint) <= 44) or not mint.isalnum():
        return None
    try:
        js = _get(key, f"/onchain/networks/solana/tokens/{mint}", {"include_inactive_source": "true"})
        if js is None:
            return None
        a = js["data"]["attributes"]
        price = float(a.get("price_usd") or 0)
        supply = token_supply_rpc(mint)
        mcap = price * supply if supply else float(a.get("fdv_usd") or 0)
        return {"name": a.get("name"), "symbol": a.get("symbol"), "price_usd": price, "supply": supply,
                "mcap_usd": mcap, "supply_source": "Solana RPC getTokenSupply" if supply else "CoinGecko fdv_usd",
                "last_trade_timestamp": a.get("last_trade_timestamp")}
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def next_wall(mcap: float) -> tuple[str, float] | None:
    above = [(n, T) for n, T in WALLS.items() if T > mcap]
    return min(above, key=lambda t: t[1]) if above else None
