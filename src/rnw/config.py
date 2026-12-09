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
SOLANA_RPC = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
RPC_RPS = 4.0


def coingecko_key() -> str | None:
    """Key from the environment (Streamlit/CI) or from .env, without echoing it."""
    k = os.environ.get("COINGECKO_API_KEY")
    if k:
        return k.strip()
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("COINGECKO_API_KEY="):
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                return v or None
    return None
