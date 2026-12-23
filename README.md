# The $1M Wall

**Do pump.fun tokens top out just under $1M?** A little. About 205 more tokens peaked just under $1M than the trend predicts. But 94.3% of tokens that reached $905k still went past $1M; 95.1% were expected to.

We checked 100,000 Solana pump.fun graduates against one test fixed in advance.

**Hackathon result:** submitted to CoinGecko × Superteam "Long Tail" (Analytics, Data & Media); not in the top 3 of 907 submissions (winners announced 22 Dec 2026).

> **Verdict: Weak wall.** Normalised wall ratio at $1M: **1.19** (95% CI 1.08–1.31). At $1M, the 95% interval puts the wall between 1.08× and 1.31×.

## Summary
We fixed the test in advance, then screened 99,998 pump.fun graduates from Aug–Oct 2026 with CoinGecko daily candles; the 32,918 that traded above $250k were priced to the minute. Verdict: weak wall. Tokens were 1.19× more likely to peak just below $1M than a smooth curve predicts (95% CI 1.08–1.31; 914 against 652 tokens), ranking first against 13 placebo levels. $500k shows the same (1.19×); $5M and $10M show nothing. The effect is small: 94.3% of tokens that reached $905k went on past $1M, against 95.1% expected. It is also fragile. It appears with the pre-registered peak (highest traded minute close) but not with hourly highs (1.06×, 0.97–1.15) or hourly closes (0.89×, 0.75–1.04). There is no excess at 10,000 SOL (1.04×). The subsample meant to separate $1M from 10,000 SOL was too small to confirm it (1.08×, 0.93–1.25), so the pre-registered attribution headline is "The $1M wall is a myth". Four of 13 placebo intervals exclude 1. One robustness run (dropping supply-flagged tokens) failed the pre-set bootstrap rule (1.4% bad draws) and is reported as failed; with nominal 1B supply the ratio is 1.13× (1.03–1.24).

> Pre-registered attribution headline (§7, 'neither'): 'The $1M wall is a myth.' The excess was not confirmed where $1M and 10,000 SOL are far apart (1.08×, 0.93–1.25, 322 tokens per side: too few to tell), and there is none at 10,000 SOL (1.04×, 0.95–1.14).

**Limits**
- Peak definition: the excess appears with the pre-registered peak (highest traded minute close) but not with hourly highs (1.06×, 0.97–1.15) or hourly closes (0.89×, 0.75–1.04).
- The strict SOL subsample at 10,000 SOL gives 1.28× (1.04–1.65) from 132 tokens per side. It does not count: the pre-registered floor is 200 per side.
- 4 of 13 counted placebos have CIs excluding 1 ($722k 1.12, $1.32M 0.83, $1.38M 0.85, $7.20M 1.26). The CI understates the method's noise; the rank (#1 of 14) is the safer reading.
- The excess below $1M is about 205 tokens; the shortfall above is only about 16. It is extra mass below, not a matching hole above.
- 99,998 of 100,020 sampled pools were priced (22 daily-data errors).
- 0.4% of supply-flagged tokens have supply above 1B (max 2.0B), so §1.5's "supply ≤ 1B" is not exact.
- The 14,740 SOL fee test and 3 of the 16 placebos could not be fitted.
- §5.4's ">1% bad draws" rule was applied per run: 'drop supply-flagged tokens' had 1.4% bad draws and is reported as failed (cause not known). With nominal 1B supply the ratio is 1.13× (1.03–1.24).

**Live app:** https://round-number-walls.streamlit.app

**Demo video (2:55):** a narrated walkthrough of the app: https://youtu.be/090N8ltPUr4. Voice-over is AI-generated (ElevenLabs voice library); script written for this project.

![Headline chart](docs/screenshots/01_headline.png)

## What we found
- **$1M:** W = 1.19 (95% CI 1.08–1.31). Among $1M and the placebo levels with at least 100 tokens per side, $1M ranks #1 of 14 (ranked on z = ln W / SE).
- **Other round levels** ($500k, $5M, $10M, Holm-adjusted): $500k → W = 1.19 (1.06–1.34), Weak wall; $5M → W = 0.99 (0.82–1.19), Not enough tokens to tell; $10M → W = 1.04 (0.85–1.26), Not enough tokens to tell
- **USD or SOL?** Pre-registered attribution headline (§7, 'neither'): 'The $1M wall is a myth.' The excess was not confirmed where $1M and 10,000 SOL are far apart (1.08×, 0.93–1.25, 322 tokens per side: too few to tell), and there is none at 10,000 SOL (1.04×, 0.95–1.14).
- **Pass-through:** of tokens that reached about $905k, 94.3% (95% CI 93.9%–94.6%; 15,059 of 15,973) went on to reach $1M. This is a base rate, not a forecast.
- **Coverage:** of the on-chain graduates whose screened peak fell in $500k–$2M, the trade-sampling + screener lists found 34% (trades 34%, screener 6%; n = 12,950).

Why the headline is the *normalised* ratio: peak market caps fall steeply with size, so even with no wall more tokens peak just below any level than just above it. A raw ratio of about 1.1–1.3 is expected by chance. W divides the observed below/above ratio by the ratio a smooth curve predicts, so W = 1 means no wall.

## How it works
1. **Cohort (Solana on-chain).** Every pump.fun `migrate` / `migrate_v2` instruction from 1 Aug to 31 Oct 2026, found through the migration account `39azUY…jUJjg`, gives each graduate's PumpSwap pool and mint. Cohort source used: onchain_migrations (v1.1 primary, v1.2 parser), hash subsample p=0.9752: 100,020 of 102,544 graduates.
2. **Peaks (CoinGecko).** Daily OHLCV screens every pool. For tokens that ever traded above $250k, branch-and-bound over hourly and minute candles finds the highest 1-minute close with at least $500 traded.
3. **Market cap (Solana RPC).** Price × total supply from `getTokenSupply`, not an assumed 1B; tokens deviating by more than 0.1% are flagged.
4. **Estimator.** Poisson fit of a cubic to peak counts in 5% log bins, leaving out windows around round levels, plus a token bootstrap clustered by launch day (2,000 draws). Checks: placebos, $500k/$5M/$10M, and a SOL-denominated version, because $1M ≈ 10,000 SOL when SOL ≈ $100.
5. **Snapshot:** 10 Dec 2026 07:35 UTC.

## How CoinGecko API is used
| Endpoint | Used for |
|---|---|
| `GET /onchain/networks/solana/pools/{pool}/ohlcv/day\|hour\|minute` | Peak market cap per token (screen, then branch-and-bound to the minute) |
| `GET /onchain/networks/solana/pools/multi/{addresses}` | Pool metadata (DEX, creation time, base/quote token) |
| `GET /onchain/networks/solana/tokens/{wSOL}/trades/range` | Trade-minute sampling (coverage check) |
| `GET /onchain/pools/megafilter?networks=solana&dexes=pumpswap` | Second coverage list; live "near a wall" list (FDV filters) |
| `GET /coins/solana/market_chart/range?interval=hourly` | SOL/USD at each peak hour (SOL-denominated analysis) |
| `GET /onchain/networks/solana/tokens/{mint}` | "Check a token" page |
| `GET /key` | Budget checks |

All raw responses are cached locally and never committed; only derived aggregates (`results/aggregates.json`) are in the repo. CoinGecko calls used: 205,113.

## How Solana is used
- **On-chain graduate list:** `getSignaturesForAddress` on the pump.fun migration account, plus `getTransaction` for each signature, decoding the pump program's `migrate` and `migrate_v2` instructions (mint = account #2; pool = the account after the PumpSwap program). This is the complete graduate list; a deterministic hash subsample of it is screened. CoinGecko's screener returned 0 of 79 graduates in our probe (among graduates that peaked at $500k–$2M it found 6%).
- **Supply:** `getTokenSupply` for every token above the $250k screen (market cap = price × on-chain supply).
- **Protocol constants read on-chain:**
  - pump.fun `Global` account: bonding-curve reserves, so graduation = 410.88 SOL market cap;
  - PumpSwap `FeeConfig`: 25 market-cap fee tiers (`data_public/pumpswap_fee_tiers_2026-12-09.csv`).

## Pre-registration
- [`prereg-v1`](../../tree/prereg-v1) (`f14d5e9`) was tagged before any peak was pulled.
- [`prereg-v1.1`](../../tree/prereg-v1.1) (`091fb0a`) amends the cohort source to the on-chain list and adds the clean-subsample rule.
- [`prereg-v1.2`](../../tree/prereg-v1.2) (`0ac1ccc`) fixes the on-chain enumeration (pump.fun's `migrate_v2` instruction, used by most graduations from late July 2026) and screens a deterministic hash subsample of about 100k graduates to stay within the CoinGecko call budget. 
- [`prereg-v1.3`](../../tree/prereg-v1.3) (`9f8eac4`) lets the screen wait (until 10 Dec 12:00 UTC at the latest) for the complete on-chain list after a network outage.
- [`prereg-v1.4`](../../tree/prereg-v1.4) (`f273125`), tagged after the blinded count but before any peak was opened, adds the full §9 robustness set, roundness tiers, a density test, a nominal-supply check, a capped-search check, a descriptive level scan, the CI bound line and a design-only guard against one-sided fits. It also records the 150k → 215k CoinGecko call-cap deviation.
- The full plan, estimator and verdict wording are in `notes/prereg.md`. The prior-art check is in `notes/prior_art.md`.

v1.1–v1.3 were tagged before the screen started.

**Deviations after the tag** (full text in `notes/prereg.md`):
- CoinGecko call cap raised from 150k to 215k during the fine stage (operational; no analysis rule changed). The run used 205,113 calls.
- Headline display (11 Dec, after results): the code's automatic "neither" headline, title and sentence are not shown as the finding. The page leads with the primary verdict and quotes the §7 headline verbatim. `results/aggregates.json` is unchanged.
- §5.4's 1% bootstrap rule was applied per run: "drop supply-flagged tokens" is reported as failed.

## Limitations
- Market cap = price × **total** supply at the snapshot, not at the peak. On-chain circulating supply isn't observable.
- One pool per token (the PumpSwap migration pool). A high printed in another pool is missed.
- pump.fun graduates only; other launchpads may differ.
- The fee-tier test at 14,740 SOL turned out not to be estimable under the pre-registered bin rules: too few bins remain after excluding the 10k/20k/25k SOL windows. It is reported as such.
- These are descriptive base rates. **Not financial advice.**

## Run it yourself
```bash
uv sync                                    # Python 3.12
cp .env.example .env                       # add COINGECKO_API_KEY (Analyst plan); optional SOLANA_RPC_URL
uv run pytest -q                           # network-free tests
uv run python scripts/onchain_cohort.py    # on-chain graduate list (Solana RPC, resumable)
uv run python scripts/discover.py          # coverage lists (CoinGecko)
uv run python scripts/blinded_count.py     # screen + peaks (counts only)
uv run python scripts/build_results.py     # estimator -> results/aggregates.json
uv run streamlit run app/streamlit_app.py  # app (reads aggregates; live pages need the key in .streamlit/secrets.toml)
```

![Every test: other levels](docs/screenshots/03_every_test.png)
![Method and limitations](docs/screenshots/02_method.png)

## Credits and disclosure
- Data by [CoinGecko API](https://www.coingecko.com/en/api). On-chain data via Solana RPC.
- Built 9–11 Dec 2026 for the CoinGecko × Superteam "Long Tail" hackathon (Analytics, Data & Media track).
- **AI assistance:** AI coding agents (Claude Code) wrote the code, the pre-registration text and these write-ups, and an AI reviewer checked the plan and the results. Nat set the question and made the decisions. All results come from the code in this repo.
- The author also submitted a separate, unrelated entry to the Trading track.
