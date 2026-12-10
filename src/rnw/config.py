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
CG_BUDGET = 215_000             # prereg §1.5 said 150k; raised 11 Dec 2026 (operational note in notes/STATUS.md, Nat)
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
PUBLIC_RPC_RPS = 4.0      # public mainnet-beta: ~40 req / 10 s per method per IP
KEYED_RPC_RPS = float(os.environ.get("SOLANA_RPC_RPS", "8"))  # free-plan providers: 10-15 RPS; stay below


def _env_file_value(name: str) -> str | None:
    """Tolerates `export NAME=`, spaces around '=', quotes, CRLF and a BOM. Never prints the value."""
    env = ROOT / ".env"
    if env.exists():
        found = None
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line.startswith("export "):
                line = line[len("export "):].lstrip()
            k, sep, v = line.partition("=")
            if sep and k.strip() == name:
                v = v.split(" #", 1)[0].strip().strip('"').strip("'").strip()
                if v:
                    found = v          # last non-empty assignment wins; empty placeholders are skipped
        return found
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
