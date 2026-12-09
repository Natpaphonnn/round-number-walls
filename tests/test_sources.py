"""On-chain migration parser: both pump.fun instructions (`migrate`, `migrate_v2`; prereg v1.2)."""
from rnw.solana_rpc import (MIGRATE_DISCRIMINATOR, MIGRATE_V2_DISCRIMINATOR, PUMP_AMM, PUMP_PROGRAM,
                            PUMP_WITHDRAW_AUTHORITY)
from rnw.sources import b58decode, parse_migration_tx

ALPH = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big"); out = ""
    while n:
        n, r = divmod(n, 58); out = ALPH[r] + out
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + out


def fake_tx(disc, pool_index, err=None, inner=False, withdraw=PUMP_WITHDRAW_AUTHORITY):
    n_acc = 29 if pool_index == 10 else 24
    accs = [f"Acc{i:02d}" for i in range(n_acc)]
    accs[1], accs[2], accs[pool_index - 1], accs[pool_index] = withdraw, "MINTxxpump", PUMP_AMM, "POOLaddr"
    keys = ["Signer"] + accs + [PUMP_PROGRAM]
    ix = {"programIdIndex": len(keys) - 1, "accounts": list(range(1, n_acc + 1)), "data": b58encode(disc + b"\x01" * 8)}
    msg = {"accountKeys": keys, "instructions": [] if inner else [ix]}
    meta = {"err": err, "innerInstructions": [{"index": 0, "instructions": [ix]}] if inner else [], "loadedAddresses": {}}
    return {"blockTime": 1785542544, "transaction": {"message": msg}, "meta": meta}


def test_b58_roundtrip():
    assert b58decode(b58encode(MIGRATE_V2_DISCRIMINATOR)) == MIGRATE_V2_DISCRIMINATOR


def test_parses_migrate_v1():
    r = parse_migration_tx(fake_tx(MIGRATE_DISCRIMINATOR, 9))
    assert (r["pool_address"], r["base_mint"], r["source"]) == ("POOLaddr", "MINTxxpump", "onchain_migrate")


def test_parses_migrate_v2_layout():
    r = parse_migration_tx(fake_tx(MIGRATE_V2_DISCRIMINATOR, 10))
    assert (r["pool_address"], r["base_mint"], r["source"]) == ("POOLaddr", "MINTxxpump", "onchain_migrate_v2")


def test_parses_v2_as_cpi():
    assert parse_migration_tx(fake_tx(MIGRATE_V2_DISCRIMINATOR, 10, inner=True))["pool_address"] == "POOLaddr"


def test_rejects_failed_other_and_wrong_authority():
    assert parse_migration_tx(fake_tx(MIGRATE_V2_DISCRIMINATOR, 10, err={"x": 1})) is None
    assert parse_migration_tx(fake_tx(bytes([228, 69, 165, 46, 81, 203, 154, 29]), 10)) is None   # anchor event CPI
    assert parse_migration_tx(fake_tx(MIGRATE_V2_DISCRIMINATOR, 10, withdraw="Other")) is None
