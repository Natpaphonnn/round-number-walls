# Pre-registration: "The $1M Wall" (repo `round-number-walls`)
**Status: DRAFT v0.2, 9 Dec 2026. Written to the FABLE R2 spec (A3, B5–B8). NOT TAGGED.**
Order of steps:
1. FABLE R3 review of this file.
2. Commit and tag `prereg-v1`.
3. Only after the tag: any histogram, ratio or below/above split of real peaks.

Before the tag, the only real-data outputs allowed are the blinded counts in §8, plus checks that involve no peaks (pool counts per day, supply checks, SOL price series).

- Tagline: *"Do Solana tokens really stall just below $1M?"* If the verdict is "Myth" (§6), the title becomes **"The $1M Wall Is a Myth"**.
- Claim tested, not assumed: "Tokens are N× more likely to peak just below $1M market cap than just above."
- A null result is a valid finding.

Items marked **[R3?]** are places where I made a call the spec did not fully settle. Each one is listed in §11 for the reviewer.

---

## 1. Cohort and data budget

### 1.1 Primary cohort
- **PumpSwap pools** (`dexes=pumpswap`) on Solana, discovered with `GET /onchain/pools/megafilter?networks=solana&dexes=pumpswap&sort=pool_created_at_desc`.
- Discovery runs in 24 h `pool_created_hour_min/max` slices with 2 h overlap. Results are de-duplicated by pool address and filtered on the exact `pool_created_at`.
- Why PumpSwap: one launch path (pump.fun bonding curve → PumpSwap) and uniform 1B supply.
- Only pools whose base token is the launched token are kept. Pools with SOL or a stablecoin as base are dropped.
- **One pool per token**: the earliest-created PumpSwap pool, which is the canonical migration pool.

### 1.2 Secondary cohort
Other Solana DEXes in the megafilter, excluding bonding-curve DEX ids (`pump-fun`, `raydium-launchlab`, `meteora-dbc`, and any other curve id in `/onchain/networks/solana/dexes`; the list is frozen and committed at pull time). Same pipeline. Reported separately and never pooled into the headline.

### 1.3 Window
- **Start:** pools created **1 Aug – 31 Oct 2026** (UTC).
- **Cohort end ≥ 40 days before the snapshot.** The snapshot is the per-pool fetch time of the daily OHLCV. With a cohort ending 31 Oct, the snapshot must be at or after **10 Dec 2026 00:00 UTC**. A pull started earlier uses a cohort end of snapshot − 40 d.

### 1.4 Extension rule (written in advance)
- Run the **blinded count** (§8): the number of settled primary peaks with market cap in [0.5T, 2T] at **T = $1M**.
- If it is **< 4,000**, extend the cohort **back one calendar month** (Jul, then Jun, …) and recount.
- Stop at the first of:
  - (a) count ≥ 4,000;
  - (b) the next month would push projected calls past the budget (§1.5);
  - (c) the next month fails the megafilter-completeness criterion taken from the Trading project's **result** [placeholder, to be inserted after I receive it; months judged incomplete are not added];
  - (d) 1 Jan 2026 reached.
- Whatever count results is used. If it is below 4,000, the report says so.

### 1.5 Call path and budget
- Call path:
  1. megafilter pages;
  2. **daily OHLCV screen** for every pool;
  3. hourly and minute pulls (§3) **only for pools whose screened peak** (max daily high × supply) **> $60k**.
- Budget: **≤ 150,000 CoinGecko calls** for this project and **≤ 200 RPM**. The client throttles to 180 RPM. The Trading project uses the other 250k.
- Projected calls are checked against the remaining credit (`GET /key`) before each extension step.

## 2. Market cap and supply (B7)
- **Supply S_i** = total supply from Solana RPC **`getTokenSupply(mint)`** (uiAmount) at the snapshot.
- **Market cap = USD price × S_i**. This is total supply, i.e. FDV; it matches the pump.fun / GeckoTerminal "market cap".
- Flag a token if |S_i − 1,000,000,000| / 1e9 > 0.1%. **The primary analysis keeps flagged tokens. The robustness check drops them.**
- Throughput fallback, only if per-token `getTokenSupply` is infeasible on public RPC: the mint `supply` field via `getMultipleAccounts(jsonParsed)`, validated by exact equality against `getTokenSupply` on a 5% random sample. On 9 Dec both methods returned identical raw supply for BONK.
- Limitation: supply is current, not at the peak. For pump.fun mints, mint authority is revoked at creation, so supply can only fall (burns).

## 3. Peak definitions (B5)
Source: `GET /onchain/networks/solana/pools/{pool}/ohlcv/{day|hour|minute}?currency=usd&token=base` → `[ts, o, h, l, c, volume_usd]`. Empty intervals are skipped.

**Primary peak P_i = highest MINUTE CLOSE with minute volume ≥ $500, × S_i.**
1. Daily candles for the pool's whole life (screen).
2. Hourly candles for the **3 days with the highest daily high**. These 3 days are guaranteed to contain the 3 highest hourly highs: any other day's daily high is ≤ the 3rd-highest hour's high.
3. Take the **3 hours with the highest hourly high**.
4. Pull 1-minute candles for each of those hours **±1 h** (3 h windows; overlapping windows merged).
5. P_i = the largest minute close among minutes with volume_usd ≥ $500. If the top minute fails the floor, take the next qualifying one, and so on.
6. If no minute in the windows qualifies, the token has no primary peak. It is excluded from the primary analysis, and the count is reported.

**Secondary peaks** (robustness):
- (a) **hourly high**: the max hourly high, exact from step 2;
- (b) **hourly close**: the max hourly close. Found by branch-and-bound: visit days in descending daily high, fetch their hourly candles, and stop once the next day's daily high ≤ the best close so far.

## 4. Eligibility

### 4.1 Settled rule
- The **running high** is the running max of the daily-high series.
- A token enters only if **(no new running high in the 14 days before the snapshot) OR (last daily close ≤ 50% of the running high)**.
- Robustness: 7 and 30 days.
- The **unsettled count** is reported, per threshold window, in the blinded count and in the results.
- Why: a token still making highs, or within 2× of its high, may not have peaked yet.

### 4.2 Graduation band
- The pump.fun bonding curve graduates at a fixed SOL level. **On-chain check, 9 Dec 2026**: pump.fun `Global` account `4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5SKy2uB4Jjaxnjf` (program `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`, slot 479,248,734):
  - `initial_virtual_token_reserves` = 1,073,000,000;
  - `initial_virtual_sol_reserves` = 30 SOL;
  - `initial_real_token_reserves` = 793,100,000;
  - `token_total_supply` = 1,000,000,000.
- Constant product → at graduation (all 793.1M curve tokens sold): real SOL = 85.005 SOL, price = 4.1088e-7 SOL/token, **market cap = 410.88 SOL**.
- **Rule:** drop every token whose peak < **620 SOL-equivalent**, i.e. 1.5 × 410.88 = 616 SOL, rounded up. SOL-equivalent = peak USD market cap ÷ SOLUSD at the peak hour, using hourly `/coins/solana/market_chart/range`.
- Limitation: the curve constants are today's values. Any change during Aug–Oct 2026 would show up as a shift in the post-migration opening market cap. That opening level is checked against 410.88 SOL as a peak-free validation (median of first-hour open market cap / SOLUSD); the result is reported.

### 4.3 PumpSwap fee-tier breakpoints
- Read on-chain on 9 Dec 2026 from the pump fee program (`pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ`), `FeeConfig` PDA `5PHirr8joyTMp9JMm6nW7hNDVyEYdkzDqazxPD7RaTjx` (seeds `"fee_config"`, PumpSwap program `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA`), slot 479,248,930.
- 25 tiers keyed to **market cap in SOL**. Breakpoints (SOL):
  - 420 (creator fee 30 → 95 bps; total 125 → 120 bps);
  - then 1,470, 2,460, 3,440, 4,420, 9,820, 14,740, 19,650, 24,560, 29,470, 34,380, 39,300, 44,210, 49,120, 54,030, 58,940, 63,860, 68,770, 73,681, 78,590, 83,500, 88,400, 93,330, 98,240. Each step after 420 cuts the creator fee by 2–5 bps.
- The decoded table is committed as `data_public/pumpswap_fee_tiers_2026-12-09.csv`. Tiers were introduced on 1 Sep 2025 (pump.fun "Dynamic Fees V1"). Today's on-chain values are assumed for the cohort.
- **Collision:** 9,820 SOL ≈ **$0.98M at SOL $100**. The fee breakpoint nearest $1M moves with the SOL price, but $1M does not.
- How they become "excluded levels" **[R3?]**:
  - (a) In every fit, any 0.05 bin overlapping [ln(F·SOL_p05), ln(F·SOL_p95)] is dummied, for the breakpoints **420, 1,470, 2,460, 4,420 and 9,820 SOL** (the only breakpoints within ln T ± 0.8 of $100k, $500k or $1M at plausible SOL prices). **Exception:** the threshold's own excluded window is already dummied.
    - SOL_p05 and SOL_p95 are the 5th and 95th percentiles of hourly SOLUSD over 1 Aug – snapshot. That series comes from the SOL price, not from peaks.
  - (b) **Separation test**, pre-stated. Split eligible tokens at the median SOLUSD at the peak hour, and estimate the $1M ratio in each half.
    - A USD wall stays at $1M in both halves.
    - A fee wall moves to 9,820 × SOL price.
    - Also reported: bunching at 9,820 SOL on x_SOL = ln(peak in SOL), same estimator.
  - (c) The placebo grid (§5.4) skips ±0.2 around 9,820 × median SOLUSD. It does **not** skip every breakpoint: above about 14,740 SOL the breakpoints are less than 0.4 log units apart, so skipping all of them would remove every placebo above about $1.4M.

### 4.4 Thresholds
- Primary: **$1M**. Family: **$100k, $500k, $5M, $10M**.
- **$100k is exploratory.** Its fit window (ln T ± 0.6 = $55k–$182k) overlaps the 620 SOL drop, about $50k–$80k at SOL $80–130.

## 5. Estimator (B6)

### 5.1 Variable and bins
- x = ln(P_i in USD). SOL version as robustness: x_SOL = ln(P_i / SOLUSD at the peak hour), with thresholds 1k, 5k, 10k, 50k and 100k SOL.
- Fit window: **ln T ± 0.6**. Robustness ±0.45 and ±0.8.
- **Bin width 0.05.** Robustness 0.025 and 0.10. Bins are aligned so that ln T is a bin edge.

### 5.2 Excluded window and dummies
- Own excluded window, relative to ln T: **[−0.15, +0.10)**. Robustness [−0.10, +0.10) and [−0.20, +0.15).
- **Dummied bins:**
  - each bin in the own window;
  - each bin overlapping the [−0.15, +0.10) window of **any other round level**. Round levels are 1×, 2×, 2.5×, 3× and 5×10^k for k = 4…7, i.e. $10k–$50M;
  - the fee-tier bands from §4.3(a).

### 5.3 Counterfactual and estimands
- Counterfactual: **Poisson regression** of bin counts on a **cubic** in the bin midpoint (centred at ln T), plus **one dummy per dummied bin**. Robustness: orders 2 and 4.
- The counterfactual for each bin is the polynomial prediction with the dummies switched off.
- Estimands:
  - **b** = Σ(obs − cf) over the excluded bins below ln T (excess mass);
  - **m** = Σ(cf − obs) over the excluded bins at or above ln T (missing mass);
  - also b/cf_below, normalised.
- **HEADLINE: the normalised wall ratio**
  W(T) = [obs(ln T − 0.10, ln T) / obs(ln T, ln T + 0.10)] ÷ [cf(same below) / cf(same above)],
  with 0.10 on each side (two 0.05 bins each).
  **The raw ratio is never the headline.** A smooth, falling, power-law density gives a raw ratio of about 1.2–1.3 with no wall. Example: density ∝ e^{−x} gives (e^{0.1} − 1)/(1 − e^{−0.1}) = 1.105 per 0.10 side; steeper tails give more. The raw ratio is shown only next to W, with that explanation.

### 5.4 Uncertainty
- **Bootstrap over tokens, clustered by pool-creation day (UTC):** resample days with replacement; 2,000 resamples; full refit in each; seed **20261209**.
- 95% percentile CIs.
- Two-sided bootstrap p-value for H0: log W = 0, computed as 2·min(share of draws with log W* ≤ 0, share ≥ 0), with a floor of 1/2000.

### 5.5 Placebos
- Pseudo-thresholds every **0.1 log units** from ln($80k) to ln($12M).
- Skip any point within **±0.2** of:
  - any round level (§5.2);
  - 9,820 SOL × median SOLUSD (§4.3c);
  - the graduation band, i.e. any point with T·e^{−0.2} < 620 SOL × SOL_p95.
- Each placebo gets the same estimator, with its own dummies.
- Report **$1M's rank** among the placebos by W.
- With today's grid, the round-level skips alone leave **15 placebos** in $80k–$12M (computed in `rnw.estimator.placebo_grid`). The spec expected about 40 **[R3?]**. Fallback written in advance: if fewer than 20 placebos remain, the grid step becomes 0.05. Neighbouring placebos then share data, which is disclosed.

### 5.6 Roundness tiers (descriptive)
- Tier 1: 10^k.
- Tier 2: 5×10^k.
- Tier 3: other round (2, 2.5, 3 ×10^k).
- Tier 4: not round, i.e. the placebos.
- Report pooled log W by tier: inverse-variance weights from the bootstrap; levels with ≥ 200 tokens per side.

### 5.7 Cross-checks
- **Density test at ln T:** `rddensity` (Cattaneo–Jansson–Ma), local-polynomial density discontinuity test, default bandwidth. If the Python port is unavailable, use McCrary (2008) with a bin width of 0.05 and the default bandwidth.
- **Pass-through rate:** among tokens whose peak reached ≥ 0.9T, the share whose peak reached ≥ T. Wilson 95% CI. Compared with the same statistic at every placebo level ("ordinary levels").

## 6. Primary test, family, verdict words (pre-stated)

### 6.1 Tests
- **Primary:** W($1M), single and pre-specified, with a 95% bootstrap CI.
- **Family:** W at $100k (exploratory), $500k, $5M and $10M, with **Holm** adjustment across these four.

### 6.2 Verdict
- "Per side" means the observed count in each 0.10 headline window.
- Rules are applied in this order; the first match wins:

| Verdict | Condition |
|---|---|
| **Wall** | W ≥ 1.3 **and** CI lower bound > 1.1 **and** $1M ranks above all placebos, or all but one |
| **Weak wall** | 1.1 ≤ W < 1.3 **and** CI lower bound > 1.0 [R3?: the spec gives only "1.1–1.3"; I added "lower bound > 1"] |
| **Myth** | CI entirely inside [0.9, 1.15] **and** ≥ 300 tokens per side |
| **Not enough tokens to tell** | anything else |

- **Low-n fallback:** if $1M has < 200 tokens per side, the lead is a **pooled estimate**.
  - Stack all five thresholds on distance d = x − ln T. The fit windows are disjoint, because neighbouring thresholds are ≥ ln 2 = 0.69 apart.
  - Sum bin counts over d and apply the same estimator.
  - The verdict words apply to the pooled W.
  - $1M is shown in a forest plot with the other four thresholds and the pooled estimate.

## 7. USD vs SOL
Reported **only if** SOLUSD at the peak hours varies by ≥ 15% across the eligible cohort, defined as p90/p10 of SOLUSD at the peak hour ≥ 1.15. Otherwise the app says **"USD and SOL walls not separable in this cohort"**. The separation test of §4.3(b) is reported either way.

## 8. Blinded count (the only real-peak output before the tag)
- `scripts/blinded_count.py` runs §1–§4 and writes peaks to `data/derived/peaks_blind.parquet`. That file is gitignored and **not opened before the tag**.
- It prints **only** these, per threshold:
  - n eligible;
  - n with settled primary peak in **[0.5T, 2T]**;
  - n in **[ln T − 0.10, ln T + 0.10)**, combined (not split);
  - n unsettled;
  - n with no qualifying minute;
  - n below 620 SOL;
  - n with supply flags.
- **No below/above split, no histogram, no ratio.**
- The [0.5T, 2T] count at $1M drives §1.4. The combined ±0.10 count, halved, is the projected per-side n used for §6.2's < 200 fallback. That projection is the one place where n is decided before the split is seen.

## 9. Robustness (all reported; none chosen after seeing results)
- Peak: hourly high; hourly close.
- Settled rule: 7 d and 30 d.
- Fit window: ±0.45, ±0.8.
- Bin width: 0.025, 0.10.
- Excluded window: [−0.10, +0.10), [−0.20, +0.15).
- Polynomial order: 2, 4.
- Drop supply-flagged tokens.
- SOL denomination.
- Secondary cohort (non-PumpSwap DEXes).
- Cohort months separately.

## 10. Presentation (B8, for later; fixed now so the result can't shape it)
- **Chart 1:** bars of peak market cap for **$300k–$3M** on a log axis, with the counterfactual line and its bootstrap CI band, and a vertical line at $1M. The excess is shaded. The title states the finding in words, e.g. "Tokens are W× more likely to stall just below $1M than the curve predicts" or "No wall at $1M".
- **Chart 2:** placebo strip. W with CI for every placebo, $1M highlighted, and its rank.
- **Live "near a wall" list:** tokens currently within 10% below $1M (and below the family thresholds), each with the historical **pass-through rate** and its Wilson CI, labelled **"base rate, not a forecast, not advice"**. If the key is missing, the page falls back to static results.
- Every data view carries "Data by CoinGecko API" attribution, and the endpoint used is named under each chart.

## 11. Open points for FABLE R3
1. Fee-tier "excluded levels": I propose dummies for 5 breakpoints, a separation test, and a placebo skip only around 9,820 SOL (§4.3) instead of skipping every breakpoint. Literal application would remove all placebos above about $1.4M.
2. Placebo count: the specified grid leaves 15, not about 40 (§5.5). I propose a fallback to a 0.05 step below 20.
3. "Weak wall": I added a CI lower bound > 1.0 (§6.2).
4. "Per bin" read as "per 0.10 headline side" (§6.2, §8).
5. Settled rule computed on the daily series (running high and last close), not minute data.
6. The megafilter completeness criterion for §1.4(c) is waiting on the Trading project's result.
7. Snapshot ≥ 10 Dec 00:00 UTC, required by the 40-day rule with an end date of 31 Oct.

## Deviations
None yet.
