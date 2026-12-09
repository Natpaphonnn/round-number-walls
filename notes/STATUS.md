# STATUS: 9 Dec 2026, ~04:30 UTC (session 1, continuing)

## Done
- prior_art.md; private repo; pre-push hook.
- **prereg v1.0 tagged `prereg-v1` (f14d5e9) and pushed** before any peak pull. Includes FABLE R3 fixes 1–11. SOL range checked against CoinGecko hourly data (§7).
- Code fixes from R3 done; 36 tests pass. Pipeline committed (3f8a9a4).
  - `scripts/discover.py`: list A (trade sampling) + list B (megafilter), then the union cohort.
  - `scripts/blinded_count.py`: takes any pool list; screen, supply, fine pulls; prints counts only; refuses to run without the tag.

## Completeness probe (pre-tag; pool lists and OHLCV row counts only, no prices)
Independent list = on-chain pump.fun `migrate` instructions (migration account 39azUY…jUJjg), three fixed 3 h windows.

| Window (UTC) | On-chain migrations | Megafilter PumpSwap pools | In both | On-chain pools known to CG `pools/multi` | Daily OHLCV present (sample of 10) |
|---|---|---|---|---|---|
| 19 Aug 12:00 +3h | 18 | 6 | **0** | 18/18 | 10/10 |
| 17 Sep 02:00 +3h | 19 | 13 | **0** | 19/19 | 10/10 |
| 14 Oct 19:00 +3h | 42 | 21 | **0** | 42/42 | 10/10 |

- Follow-up: **none** of the 79 on-chain migration pools, and none of their mints, appear anywhere in the full Aug–Oct megafilter list (6,074 PumpSwap pools).
- CoinGecko lists them as `pumpswap` with `pool_created_at` within ±10 s of the on-chain block time.
- **Megafilter coverage of graduated pump.fun tokens in this sample: 0/79.**
- CoinGecko calls used by the probe itself: ≈41. The ledger delta of 714 included the discovery job running at the same time.

## Amendment v1.1 (tagged `prereg-v1.1` 04:26 UTC 9 Dec, pushed)
- Primary cohort = complete on-chain pump.fun→PumpSwap migration list for Aug–Oct 2026. The union of trade sampling and megafilter becomes the coverage check, and the fallback if the list is incomplete at 10 Dec 00:01 UTC.
- A "Reverse" on the clean subsample is reported only if it also holds under the strict bounds; otherwise "not separable".
- `SOLANA_RPC_URL` was **not** in `.env` at 04:24 UTC. The enumeration started on public RPC (≤ 4 req/s) and switches to the key automatically once it appears.

## Running
- Discovery started 04:12 UTC. The megafilter list (B) is done: 6,074 pools, 448 calls. Trade sampling (A) is in progress.
- On-chain enumeration started 04:25 UTC: `scripts/onchain_cohort.py`, about 130k RPC calls, about 9–10 h on public RPC, resumable per day. Log: `data/meta/onchain_cohort.log`.
- The blinded count is queued to start automatically after discovery ends and after 10 Dec 00:01 UTC (40-day snapshot rule). Logs: `data/meta/discover.log`, `data/meta/blinded_count.log`.

## Observations
- trades/range returns newest first. 300 trades cover only the last second of the minute, so each sampled "minute" is really about 2 seconds of trading.

## Decisions pending (Nat / FABLE)
- Megafilter covers 0/79 graduates in the probe. The two-list Chapman check (prereg §1.1) will be uninformative: overlap ≈ 0 makes N̂ blow up. The probe-window on-chain coverage (§1.6) becomes the only real coverage measure.
- Option (a), a complete on-chain migration list, now looks much more valuable. It needs ≈110 RPC calls per window-hour, roughly 2,200 h of window in total; too slow on public RPC unless run for about a day or on a paid RPC.
- Clean-subsample bounds: R3 bounds decide the headline; strict bounds are a named check (prereg §7).

## Calls
- CoinGecko ledger before discovery: ≈40. Live total: `wc -l data/meta/cg_call_ledger.jsonl`.
