"""Read pump.fun graduation constants and PumpSwap fee tiers on-chain (prereg §4.2-4.3).
Run: uv run --with solders python scripts/onchain_pump_params.py   (public Solana RPC, no key)."""
import base64, csv, json, struct, sys, urllib.request
from datetime import datetime, timezone
from solders.pubkey import Pubkey

RPC = "https://api.mainnet-beta.solana.com"
PUMP_GLOBAL = "4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5SKy2uB4Jjaxnjf"
FEE_PROGRAM = Pubkey.from_string("pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ")
PUMP_AMM = Pubkey.from_string("pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA")


def account(addr):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo", "params": [addr, {"encoding": "base64"}]})
    r = json.load(urllib.request.urlopen(urllib.request.Request(RPC, body.encode(), {"Content-Type": "application/json"})))
    return base64.b64decode(r["result"]["value"]["data"][0]), r["result"]["context"]["slot"]


b, slot = account(PUMP_GLOBAL)
ivt, ivs, irt, tts = struct.unpack_from("<4Q", b, 8 + 1 + 32 + 32)
vt_end = (ivt - irt) / 1e6
vs_end = (ivs / 1e9) * (ivt / 1e6) / vt_end
grad_mcap = vs_end / vt_end * tts / 1e6
print(f"pump Global slot {slot}: virtual_token={ivt/1e6:,.0f} virtual_sol={ivs/1e9} real_token={irt/1e6:,.0f} supply={tts/1e6:,.0f}")
print(f"graduation: real SOL {vs_end - ivs/1e9:.3f}, market cap {grad_mcap:.2f} SOL")

pda, _ = Pubkey.find_program_address([b"fee_config", bytes(PUMP_AMM)], FEE_PROGRAM)
b, slot = account(str(pda))
o = 8 + 1 + 32 + 24
n = struct.unpack_from("<I", b, o)[0]; o += 4
rows = []
for _ in range(n):
    lo, hi = struct.unpack_from("<2Q", b, o); o += 16
    lp, pr, cr = struct.unpack_from("<3Q", b, o); o += 24
    rows.append({"mcap_sol_threshold": (lo | hi << 64) / 1e9, "lp_bps": lp, "protocol_bps": pr, "creator_bps": cr, "total_bps": lp + pr + cr})
out = sys.argv[1] if len(sys.argv) > 1 else f"data_public/pumpswap_fee_tiers_{datetime.now(timezone.utc):%Y-%m-%d}.csv"
with open(out, "w", newline="") as f:
    f.write(f"# FeeConfig {pda} slot {slot}; pump Global slot graduation_mcap_sol={grad_mcap:.2f}\n")
    w = csv.DictWriter(f, fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
print(f"{n} fee tiers -> {out}")
