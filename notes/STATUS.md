# STATUS: end of session 9 Dec 2026 (Bangkok time)

## Done
- **Step 0, prior art:** `notes/prior_art.md`. No prior study of market-cap bunching at round levels; the idea appears new.
- **Repo:** git initialised; private GitHub repo `round-number-walls` created; pre-push safety hook installed (`scripts/prepush_check.sh`).
- **Endpoints:** checked against the CoinGecko docs MCP (queried over HTTP, since the MCP tools need a Claude Code restart).
  - megafilter: Analyst+, 20 per page, pool-age-hour filters; docs don't say whether dead pools are returned.
  - pool OHLCV: day / hour / minute, ≤1000 rows and ≤6 months per call, Analyst history from Sep 2021.
  - token OHLCV uses the *currently* most liquid pool, so not suitable here.
  - `tokens/multi` gives `normalized_total_supply`; `/coins/solana/market_chart/range` supports `interval=hourly`.
- **On-chain facts:**
  - pump.fun graduation = **410.88 SOL** market cap (Global account).
  - PumpSwap has **25 fee tiers** keyed to market cap in SOL (`data_public/pumpswap_fee_tiers_2026-12-09.csv`).
  - The **9,820 SOL tier sits ≈ $1M at SOL ≈ $100**, a possible confound. The prereg adds a separation test.
  - Public Solana RPC: `getTokenSupply` works for single calls; batched requests are rejected with 429. `getMultipleAccounts` returns the same supply.
- **notes/prereg.md:** DRAFT v0.2, written to the FABLE R2 spec. **Not tagged.** Open points for R3 are in §11.
- **Estimator + tests:** `src/rnw/estimator.py` and `src/rnw/mcap.py`; 23 network-free tests pass.
  - Synthetic, no wall: raw ratio 1.11 (α=1) / 1.31 (α=2.6), but W = 1.006 / 1.014.
  - Known wall: W = 1.476 vs true 1.476, and 2.288 vs 2.270.
  - Bootstrap (n = 120k, clustered by day): null CI (0.97, 1.07); wall CI (2.02, 2.25) covers the true value 2.03.

## Blocked / needs Nat
1. **`.env` key is EMPTY.** I created `.env` with `COINGECKO_API_KEY=`. Nat needs to paste the Analyst key. No CoinGecko calls have been made.
2. **Trading project's megafilter-completeness result** (prereg §1.4c): needed before the cohort extension rule is final.
3. **FABLE R3 review** of `notes/prereg.md`, then tag `prereg-v1`.

## Next (10 Dec)
- Snapshot must be ≥ 10 Dec 00:00 UTC (40-day rule with cohort end 31 Oct).
- Write the fetch client (≤180 RPM, parquet cache with fetch timestamps), megafilter discovery, daily screen, hourly/minute peak pull, `getTokenSupply`, and `scripts/blinded_count.py` (counts only).
- After the tag: estimator on real peaks, rddensity / McCrary cross-check, Streamlit v1.

## Notes
- Nothing raw is committed. `notes/AGENT_PROMPT_*.md` are gitignored on purpose (local instructions).
- Analyst API credit used this session: 0 calls.
