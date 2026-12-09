"""Paths, limits and secrets loading. The API key is never printed, logged or written anywhere."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"            # gitignored: raw cache + blinded derived files
RAW = DATA / "raw"
META = DATA / "meta"
DERIVED = DATA / "derived"
CG_BASE = "https://pro-api.coingecko.com/api/v3"
CG_RPM = 180                    # hard cap below the 200 RPM agreed with the Trading project
CG_BUDGET = 150_000             # prereg §1.5
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
PUBLIC_RPC_RPS = 4.0      # public mainnet-beta: ~40 req / 10 s per method per IP
KEYED_RPC_RPS = float(os.environ.get("SOLANA_RPC_RPS", "8"))  # free-plan providers: 10-15 RPS; stay below


def _env_file_value(name: str) -> str | None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith(name + "="):
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                return v or None
    return None


def solana_rpc() -> tuple[str, float, bool]:
    """(url, max requests/s, is_keyed). Re-reads .env on every call; the URL is never printed or logged."""
    url = os.environ.get("SOLANA_RPC_URL") or _env_file_value("SOLANA_RPC_URL")
    return (url, KEYED_RPC_RPS, True) if url else (PUBLIC_RPC, PUBLIC_RPC_RPS, False)


SOLANA_RPC, RPC_RPS, _ = solana_rpc()


def coingecko_key() -> str | None:
    """Key from the environment (Streamlit/CI) or from .env, without echoing it."""
    k = os.environ.get("COINGECKO_API_KEY")
    return k.strip() if k else _env_file_value("COINGECKO_API_KEY")
