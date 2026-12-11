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

## On-chain graduate list: COMPLETE (9 Dec 15:36 UTC, parser v1.2)
- **102,544 pump.fun→PumpSwap graduations**, 1 Aug – 31 Oct 2026, one pool per mint: **Aug 34,414 · Sep 34,121 · Oct 34,009**.
  - Per day: median 1,107, min 752 (28 Oct), max 1,630 (3 Oct).
  - By instruction: `migrate_v2` 95,791, `migrate` 6,753.
- **v1.2 validation:**
  - (i) Probe windows with the v1.2 parser: 19 Aug 12–15 UTC = **139**, 17 Sep 02–05 = **141**, 14 Oct 19–22 = **193**. The v1.1 parser had given 18, 19 and 42.
  - (ii) Union pump-mint PumpSwap pools vs the list:
    - 1 Aug: 170 of 178 on the list. All 8 missing were checked on-chain, and all are user `CreatePool` pools (not graduations).
    - 4 Aug: 222 of 232 on the list. Of the 10 missing, 9 are `CreatePool` and 1 has history too long to reach its creation.
    - **0 enumeration failures.**
- **Helius:** 161,154 requests (≈ credits): `getTransaction` 157,241, `getSignaturesForAddress` 2,422, slot search 1,491. 0 public-RPC requests. No watchdog restarts.
- **Screen (prereg v1.2 A4):** p = min(1, 100,000 / 102,544) = 0.9752, so about 100k pools, screened in hash order.
- **Start rule (prereg v1.3):** the waiter will start the screen and blinded count at **10 Dec 00:01 UTC** on the on-chain cohort, because the list is already complete.

## Operational note, 11 Dec 2026 (~05:15 TH / 22:15 UTC 10 Dec): CoinGecko call cap raised 150k → 215k (Nat's decision)
- **Why.** The pre-registered screen (§1.5, v1.2 A4) passed **32,918** of 100,020 sampled graduates at ≥ $250k (daily high × nominal 1B). The fine stage had been budgeted at ≤ 30,000 calls (≈ 6 per token for ~5k tokens).
  - At 43,500/100,020 pools the ledger was at 149,311, with about 0.98 calls per pool (≈ 3.0 per fine-pulled token).
  - The code's hard stop at 150,000 would have ended the fine stage about 43% of the way through.
- **Change.** `config.CG_BUDGET` = 215,000. The shared key is 500k in total, and Trading has used about 125k. RPM stays ≤ 180 (code cap).
  - No analysis rule changes: same cohort, sample, screen, peak definition, estimator and verdicts.
  - Prereg §1.5 called 150k "hard". This note records the deviation from that budget line.
- **How.** The running process can't take a new cap, and stopping it early was not permitted here. So it stops itself at 150k (one "STOP budget" line; partial blinded files are overwritten by the rerun). It then restarts automatically with `--cohort onchain`. Every cached daily, hourly and minute file is reused, so pools already done cost almost no calls.
- **Projection.** About 205k calls in total (≈ 56k more for the remaining ~56.5k pools), leaving about 10k margin under 215k. ETA about 06:00–06:30 UTC 11 Dec.

## Blinded count complete, 11 Dec 2026 05:57:23 UTC (exit 0)
- **Cohort:** on-chain migrations (v1.1 primary, v1.2 parser), hash subsample p = 0.9752: 100,020 of 102,544 graduates. Restart (215k cap) began 10 Dec 22:18:54 UTC.
- **Counts:**
  - `n_pools` 99,998 (22 pools lost to daily-data errors, the same 22 in both runs);
  - screened under $250k 67,080; fine-pulled 32,918;
  - no qualifying minute 198; capped 1,748; supply-flagged 22,539; under 620 SOL 1,062;
  - **eligible 31,651**.
- **Window counts (split-free):**

  | Level | 0.5T–2T | ±0.10 combined | Projected per side |
  |---|---|---|---|
  | $500k | 15,266 | 2,823 | 1,270 |
  | $1M | 11,308 | 1,566 | 705 |
  | $5M | 4,610 | 676 | 304 |
  | $10M | 4,049 | 497 | 224 |
  | 10,000 SOL | 10,732 | 1,552 | 698 |
  | 14,740 SOL | 7,612 | 942 | 424 |

- **SOL buckets:** R3 1,379 / 5,788 / 4,141; strict 1,272 / 9,957 / 79.
- **Coverage at $1M vs on-chain:** n = 12,950. Trade sampling 33.6%, screener 5.9%, union 34.4%. By month the union found 44.7% (Aug), 29.6% (Sep) and 31.2% (Oct). Chapman union coverage is 88%.
- **CoinGecko calls:** 205,113 in total (cap 215,000). RPM ≤ 180.
- **Errors (restarted run):** 22 daily-data errors; 0 fine, 0 screen and 0 supply errors; 0 tracebacks; 0 rate-limit (429) responses.
- **Stop lines:** only the planned one, `2026-12-10 22:18:39Z STOP budget: project budget of 150000 calls reached`.
- **Order of events:** `prereg-v1.4` was tagged and pushed at 00:10:53 UTC on 11 Dec, before this final file was read.
