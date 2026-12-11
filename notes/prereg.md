# Pre-registration: "The $1M Wall" (repo `round-number-walls`)
**Status: v1.0 tagged `prereg-v1` (9 Dec 2026). Amendment v1.1 (bottom of this file) tagged `prereg-v1.1` before the screen/blinded count starts at 10 Dec 00:01 UTC.**
Nothing that depends on peak levels has been computed. The only real data fetched before the tag:
- hourly SOLUSD;
- on-chain pump.fun constants and fee tiers;
- a megafilter completeness probe (pool lists and OHLCV row counts only, no prices).

- Tagline: *"Do Solana tokens really peak just below $1M?"* If the verdict is "Myth", the title becomes **"The $1M Wall Is a Myth"**.
- Claim tested, not assumed: "Tokens are N× more likely to peak just below $1M market cap than just above."
- A null result is a valid finding.
- Wording rule: say **"peak just below"**, never "stall" (the data show where tokens peak, not that they pause).

---

## 1. Cohort and data budget

### 1.1 Cohort source: union of two lists, with a coverage check (R3 Q5)
Why not one list:
- The Trading project's 2025 probe found that megafilter returned 14 of 17 active pools but only **48 of 1,225 dead pools (4%)**, so megafilter alone is survivor-biased.
- This project's 9 Dec probe (§1.6) compared megafilter with an independent on-chain list of pump.fun→PumpSwap migrations.

**List A, trade-minute sampling (main source):**
- Draw minutes uniformly at random, without replacement, from the frame **1 Aug 2026 00:00 UTC – 10 Dec 2026 00:00 UTC**. This spans the full window in which cohort tokens can peak, not just their creation window. The frame is shuffled once with seed **20261209** and processed in that fixed order.
- For each minute m: `GET /onchain/networks/solana/tokens/So11111111111111111111111111111111111111112/trades/range?from=m&to=m+59&per_page=300`, **2 pages** (cursor).
- Keep trades with `pool_dex = pumpswap` and collect their `pool_address`.
- Resolve unseen pools with `GET /onchain/networks/solana/pools/multi/{≤50 addrs}?include=base_token,quote_token,dex`.

**List B, megafilter (second list):**
- `GET /onchain/pools/megafilter?networks=solana&dexes=pumpswap&sort=pool_created_at_desc`, in **daily** `pool_created_hour_min/max` slices (2 h overlap) covering the cohort creation window, paged until a page has fewer than 20 pools.

**Cohort definition:**
- PumpSwap pools with `pool_created_at` inside the cohort window (§1.3), WSOL quote, and base token ≠ SOL or stablecoin.
- **One pool per token:** its earliest-created PumpSwap pool.
- **Union of A and B.** Each token carries two flags: `found_by_trades` and `found_by_megafilter`.

**Two-list coverage check (counts only, so safe before any split is seen; reported in §8):**
- Take tokens whose **screened** peak (max daily high × 1B) lies in [0.5T, 2T] at T = $1M.
- Report: n(A), n(B), n(A∩B); coverage of A = n(A∩B)/n(B); coverage of B = n(A∩B)/n(A); and the Chapman estimate of the total, N̂ = (n_A+1)(n_B+1)/(n_AB+1) − 1.
- Caveat, stated in advance: both lists favour active tokens, so they are positively dependent. N̂ is an underestimate and the coverage figures are upper bounds.
- **Wording rule:** call the cohort "near-complete" only if union coverage n(A∪B)/N̂ ≥ 90%. Otherwise say: "a sample of N tokens, estimated to be about X% of those that reached this range".
- Coverage is also reported per creation month.

**Why size-biased selection doesn't bias W:** W compares counts just below and just above one level against a smooth curve. Selection that varies smoothly with peak size scales both sides alike and cancels. It would bias W only if the chance of being found jumped at the level, and neither source depends on the peak level. Selection does change n and the wording: results describe "tokens found", and base rates such as pass-through apply to that set.
**Robustness (named):** W for tokens found by megafilter, and W for tokens found **only** by trades.

### 1.2 Secondary cohort
Other Solana DEXes. Optional, run after the primary only if budget remains, and never pooled into the headline.

### 1.3 Window
- Pools created **1 Aug – 31 Oct 2026** (UTC).
- **Snapshot ≥ 40 days after cohort end:** daily OHLCV for the screen is fetched no earlier than **10 Dec 2026 00:00 UTC**. Discovery (lists A and B, `pools/multi`) may run earlier.

### 1.4 Extension rule (written in advance)
- If the blinded settled count in [0.5T, 2T] at $1M (§8) is **< 4,000**, extend the creation window back one month at a time (Jul, then Jun, …).
- Each extension repeats list B for the new month. For list A, it adds minutes drawn from that month onward, from the same seeded procedure extended to an earlier frame start.
- Stop at the first of: (a) count ≥ 4,000; (b) projected calls past the budget; (c) 1 Jan 2026 reached; (d) the build deadline (screening must finish by 14 Dec 2026 12:00 UTC).
- **No month is dropped for incompleteness.** Coverage is reported per month instead (R3 Q5).

### 1.5 Call path, screen and budget (R3 Q5)

| Step | Calls (estimate) | Rule |
|---|---|---|
| Megafilter daily slices (≈92 days) | ≤ 5,000 | — |
| Trade minutes, 2 pages each | ≤ 30,000 | ≤ 15,000 minutes; stopping rule below |
| `pools/multi`, 50 per call | ≈ 3,000 | — |
| **Daily OHLCV screen**, one per cohort pool | **cap 80,000** | The cap limits how many minutes are sampled |
| Hourly + minute fine pulls, screened peak ≥ **$250k** | ≤ 30,000 | ≈ 6 per token |
| SOL price, key checks | < 100 | — |
| **Total** | **≤ 150,000 (hard)** | ≤ 180 RPM; the Trading project pulls at the same time |

- **Fine-pull screen: $250k on nominal 1B supply.** A daily high is never below a minute close, and real supply can only be ≤ 1B for pump.fun mints. So no token with primary peak ≥ $250k is missed.
- **Data floor:** $250k, which exceeds the 620-SOL drop at SOL's 2026 maximum (620 × $124.42 = $77k).
- **Minute-sampling stopping rule:** sample in batches of 500 minutes and stop at the first of:
  - (i) 15,000 minutes;
  - (ii) projected screen calls (distinct cohort pools) ≥ 80,000;
  - (iii) projected total ≥ 140,000. Projection = calls used + unscreened cohort pools + 6 × (pools still to fine-pull, estimated at the running screen pass rate, or 25% before any screen);
  - (iv) 10 Dec 2026 06:00 UTC, so the screen can finish before 11 Dec.
- The number of minutes drawn is whatever these rules allow. Order and seed are fixed.

### 1.6 Completeness probe already run (9 Dec, before the tag, no prices)
- Three fixed 3-hour windows: 19 Aug 12:00, 17 Sep 02:00 and 14 Oct 19:00 UTC.
- For each, an **independent on-chain list** of pump.fun→PumpSwap migrations: every pump `migrate` instruction, found through the migration account `39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg` (= `Global.withdraw_authority`, present in every `migrate`).
- Compared with megafilter for the same hours. Results are in `notes/STATUS.md`. First window: 18 migrations on-chain; megafilter returned 0 of them (and 6 other PumpSwap pools); `pools/multi` knew all 18.
- **Pre-registered use, descriptive only:** after discovery, report the share of these on-chain migrations found by list A, by list B and by the union. This is a coverage estimate against a complete list for those 9 hours.
- Enumerating all ≈13–16k migrations on-chain is too slow on public RPC (≈110 RPC calls per hour of window). It stays a later option if a paid RPC is available.

## 2. Market cap and supply (B7; PASS)
- Supply S_i = total supply from Solana RPC **`getTokenSupply(mint)`** at the snapshot. Market cap = USD price × S_i, i.e. total supply (FDV).
- Flag a token if |S_i − 1e9|/1e9 > 0.1%. The primary analysis **keeps** flagged tokens; the robustness check drops them.
- Fallback, only if public RPC is too slow: `getMultipleAccounts(jsonParsed)` mint supply, validated by exact equality with `getTokenSupply` on a 5% sample.

## 3. Peak definitions
Source: `GET /onchain/networks/solana/pools/{pool}/ohlcv/{day|hour|minute}?currency=usd&token={mint}` → `[ts, o, h, l, c, volume_usd]`. Empty intervals are skipped.

**Primary peak P_i = highest MINUTE CLOSE with minute volume ≥ $500, × S_i.** Found exactly by branch-and-bound (R3 Q7 #5):
1. Daily candles for the pool's whole life (the screen).
2. Visit hours in **descending hourly high**. Hourly candles are fetched day by day in descending daily high, because a daily high bounds every hour in that day.
3. For each visited hour, pull its 60 minute candles. Update the best qualifying minute close (volume ≥ $500).
4. **Stop** when the next hour's high, or the next unfetched day's daily high, is ≤ the best qualifying close so far.
5. **Cap: 8 hours** of minute pulls. If the cap binds, the best qualifying close so far is used and the token is flagged `capped`; the count is reported.
6. If no visited minute qualifies, the token has no primary peak. It is excluded, and the count is reported.

**Secondary peaks** (robustness):
- hourly high: max over fetched hours, exact, since it lies in the top daily-high day;
- hourly close: branch-and-bound over days.

**SOL-denominated peak:** P_i^SOL = P_i / SOLUSD at the peak hour, from CoinGecko hourly SOLUSD.

## 4. Eligibility, levels and fee tiers

### 4.1 Settled rule (PASS)
- A token enters only if **(no new running high of the daily high in the 14 days before the snapshot) OR (last daily close ≤ 50% of the running high)**.
- Robustness: 7 and 30 days.
- Unsettled counts are reported.

### 4.2 Graduation floor (PASS)
- On-chain check, 9 Dec 2026: pump `Global` `4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5SKy2uB4Jjaxnjf`, slot 479,248,734:
  - virtual token reserves 1,073,000,000;
  - virtual SOL reserves 30;
  - real token reserves 793,100,000;
  - supply 1e9.
- This gives graduation at 85.005 real SOL = **410.88 SOL market cap**.
- **Drop tokens with peak < 620 SOL-equivalent.**
- With the $250k data floor (§1.5), this rule binds only for SOL > $403, which is outside 2026's range. It is kept for documentation and for the SOL-space analysis.
- Peak-free validation: the median first-hour open market cap / SOLUSD of cohort pools should be ≈ 411 SOL.

### 4.3 PumpSwap fee tiers (R3 Q1)
- Read on-chain on 9 Dec 2026 from `FeeConfig` `5PHirr8joyTMp9JMm6nW7hNDVyEYdkzDqazxPD7RaTjx` (fee program `pfeeUxB6…ojVZ`, seed `"fee_config"` + PumpSwap program).
- 25 tiers keyed to market cap in SOL. Breakpoints: 420, 1,470, 2,460, 3,440, 4,420, **9,820**, **14,740**, 19,650, … 98,240 SOL. After 420, each step cuts the creator fee by 2–5 bps. The table is in `data_public/pumpswap_fee_tiers_2026-12-09.csv`.
- **No fee-band dummies in the primary fit.**
  - Reason: W is computed from observed counts in the headline window, so dummies can't clean it.
  - Also, the 9,820-SOL band at SOL p05–p95 spans about $740k–$1.2M and would dummy about 11 of 24 bins.
  - Fee-band dummies are a **robustness run only**.
- **No placebo skip around 9,820 SOL.** It falls inside $1M's own skip anyway.
- **Fee-mechanism test:** W in SOL space at **14,740 SOL**, the only tier clear of every round SOL level's window. No bunching there means fee steps don't make walls. The 9,820-SOL tier sits 1.8% below 10,000 SOL and can't be told from it directly.
- Observation (unverified): the tiers look like round USD levels converted at about $204/SOL, e.g. 2,460 SOL ≈ $500k, 9,820 SOL ≈ $2M. If so, the tier landing near $1M today is a coincidence of the SOL price.

### 4.4 Thresholds (R3 Q5)
- **Primary: $1M.**
- **Family: $500k, $5M, $10M**, with Holm adjustment across the three.
- **$100k is dropped**: it sits below the $250k data floor, its window touches the graduation band, and it would take most of the fine-pull calls.

## 5. Estimator (PASS, with R3 code fixes)

### 5.1 Variable, bins, windows
- x = ln(P_i, USD).
- Fit window **ln T ± 0.6**; robustness ±0.45, ±0.8.
- Bin width **0.05**; robustness 0.025, 0.10. Bins are aligned so ln T is an edge.
- The code asserts that the fit half-width and the headline side (0.10) are whole multiples of the bin width.

### 5.2 Excluded and dummied bins
- Own excluded window: **[−0.15, +0.10)** relative to ln T. Robustness [−0.10, +0.10), [−0.20, +0.15).
- Also left out: every bin overlapping the [−0.15, +0.10) window of any **other round level** (1, 2, 2.5, 3, 5 ×10^k, $10k–$50M).
- In SOL space the same rule applies with SOL round levels.

### 5.3 Counterfactual and estimands
- **Poisson regression of bin counts on a cubic** in the bin midpoint (centred, scaled), **fitted on the non-dummied bins only**. This is equivalent to one dummy per left-out bin, but zero-count bins can't break it (R3 Q7 #1). Robustness orders 2 and 4.
- Estimands:
  - b = Σ(obs − cf) over own-window bins below ln T;
  - m = Σ(cf − obs) over own-window bins at or above ln T;
  - b/cf_below.
- **HEADLINE: normalised wall ratio**
  W = [obs(ln T − 0.10, ln T) / obs(ln T, ln T + 0.10)] ÷ [cf(same) / cf(same)].
  The raw ratio is shown only as context: a smooth power-law density gives about 1.1–1.3 with no wall.

### 5.4 Uncertainty
- Bootstrap over tokens, **clustered by pool-creation day**: 2,000 resamples, full refit in each, seed 20261209, 95% percentile CI.
- p-value for log W = 0 from the bootstrap.
- **Failed draws** (fit error) and **infinite or zero** W draws are counted and reported. If they exceed **1%** of draws, the analysis stops and the cause is investigated before any result is reported (R3 Q7 #2).
- SE(ln W) = bootstrap SD of ln W*; z = ln W / SE.

### 5.5 Placebos (R3 Q2)
- Grid every **0.05** log units from ln($80k) to ln($12M).
- **Asymmetric skip:** drop p if ln p ∈ (ln R − 0.25, ln R + 0.20) for any round level R.
- **Data floor:** drop p if ln p − 0.6 < ln(max($250k, 620 SOL × SOL max)) = ln($250k).
- This leaves **16 placebos**: $621k, 653k, 687k, 722k, 759k; $1.25M, 1.32M, 1.38M, 1.45M, 1.53M; $3.76M; $6.20M, 6.52M, 6.85M, 7.20M, 7.57M. Neighbours share data, which is disclosed.
- A placebo **counts only with ≥ 100 tokens per side**.
- **$1M is ranked on z = ln W / SE** among itself and the counted placebos.
- The rank checks the counterfactual; it is not the test. The bootstrap CI of W stays primary. The placebos nearest $1M (similar n) are the most informative and are shown first.

### 5.6 Roundness tiers (descriptive; may wait until after the tag)
Pooled ln W by tier: 10^k; 5×10^k; other round (2, 2.5, 3); not round (placebos).

### 5.7 Cross-checks
- **Density test at ln T:** rddensity or McCrary, whichever installs. May be added after the tag; method fixed here.
- **Pass-through rate** at $1M: share of tokens with peak ≥ T among those with peak ≥ T·e^{−0.10} (≈ 0.905T, aligned to bins), with a Wilson CI. Compared with:
  - (a) the **counterfactual-implied rate**: observed counts above the excluded window plus fitted counts inside it (R3 Q7 #8);
  - (b) the same rate at the **ten placebos nearest $1M**. Distant levels are not used, because pass-through depends on the local slope.

## 6. Primary test, family, verdict (R3 Q3)

### 6.1 Tests
- **Primary:** W($1M) with a 95% CI.
- **Family:** W at $500k, $5M and $10M, with Holm adjustment over these three.

### 6.2 Verdict
"Per side" means the observed count in each 0.10 headline window. Applied **in order; the first match wins**:

| Order | Verdict | Condition |
|---|---|---|
| 1 | **Wall** | W ≥ 1.3, CI lower bound > 1.1, and z above all counted placebos or all but one |
| 2 | **No meaningful wall ("Myth")** | CI inside [0.9, 1.15] and ≥ 300 tokens per side |
| 3 | **Weak wall** | CI lower bound > 1.0 |
| 4 | **Reverse** | CI upper bound < 1.0 |
| 5 | **Not enough tokens to tell** | anything else |

**Low-n fallback:** if $1M has < 200 tokens per side, the lead is a **pooled estimate**.
- Stack $500k, $1M, $5M and $10M on d = x − ln T. Each threshold has its own cubic, fitted on its non-dummied bins; W comes from summed observed and summed counterfactual counts.
- The fit windows are **not disjoint**: $500k and $1M share $549k–$911k, and $5M and $10M also overlap. Tokens there enter two rows. Inference comes from the **token-level** cluster bootstrap, which recomputes the pooled statistic from resampled tokens.
- The verdict words apply to the pooled W. $1M is shown in a forest plot.

## 7. USD vs SOL (R3 Q6)
CoinGecko's own hourly SOLUSD confirms R3's range. Monthly min–max of hourly prices:
- Jul $72.60–83.39;
- **Aug $71.02–109.27; Sep $96.43–124.42; Oct $93.78–123.37**;
- Nov $65.35–96.78;
- Dec (to 9th) $53.95–73.87.

Over Aug–Oct: p05 $73.65, p95 $120.62; 22.2% of hours < $90.5 and 22.0% > $110.5. Over 1 Aug – 9 Dec: 41.3% < $90.5 and 15.6% > $110.5. Raw series cached in `data/raw/solusd_hourly.parquet`.

| Element | Rule |
|---|---|
| Primary | W in USD at $1M, all eligible tokens |
| **Key secondary** | W in **SOL space at 10,000 SOL**, same estimator on ln(P_i / SOLUSD at the peak hour), SOL round levels left out |
| **Clean subsample** | Tokens whose peak hour had **SOL < $90.5 or > $110.5**. W at $1M (USD) and W at 10,000 SOL, each on this subsample. Runs only with **≥ 200 tokens per side**, pooled over the two outer buckets |
| Clean subsample, strict (named check, added after the R3 synthetic test) | SOL < **$81.87** or > **$122.14**, i.e. 100·e^{∓0.20}. See note below |
| Fee mechanism | W in SOL space at **14,740 SOL** |

**Note on the clean bounds**, from the synthetic test `test_sol_space_wall_under_varying_sol_price_is_not_a_usd_wall`:
- A pure 10,000-SOL wall with SOL uniform on $71–$124 gives USD W at $1M ≈ 1.00 on the full sample, so no false USD wall.
- On R3's clean subsample it gives USD W ≈ **0.90**. The SOL wall's own ±0.10 spread still reaches $1M's headline window.
- On the strict subsample it gives USD W ≈ 1.00.
- The spill-over always pushes the *other* unit's W **down**, so it can't create a false attribution. It can create a spurious "Reverse" and understate a wall in both units. Both bounds are reported; the R3 bounds decide the headline, and any disagreement is shown.

**Attribution headlines, fixed now.** Shown when the primary verdict is Wall or Weak wall, or when the SOL-space secondary is.
- "USD wall" = the primary verdict is Wall or Weak wall **and**, if the clean subsample runs, its USD CI lower bound > 1.0.
- "SOL wall" = the SOL-space verdict at 10,000 SOL is Wall or Weak wall **and**, if the clean subsample runs, its SOL CI lower bound > 1.0.

| Outcome | Headline |
|---|---|
| USD wall only | "The $1M wall is real" |
| SOL wall only | "The wall is at 10,000 SOL, not $1M" |
| Both | "Walls at both" |
| Neither | "The $1M wall is a myth" |
| Clean subsample below its floor and both flagged | "Tokens peak just below $1M, which in this period was also about 10,000 SOL. This cohort cannot tell which number traders anchor on." |

In that last case the page adds that the take-profit implication is the same while SOL is near $100, but would differ if SOL moved away.

## 8. Blinded count (runs only after the tag; counts only)
- `scripts/blinded_count.py` runs §1–§4, writes peaks to `data/derived/peaks_blind.parquet` (gitignored; not opened by any person before the analysis step), and prints **only** these per threshold ($500k, $1M, $5M, $10M; 10,000 and 14,740 SOL):
  - n eligible;
  - n settled with primary peak in **[0.5T, 2T]**;
  - n in **[ln T − 0.10, ln T + 0.10)**, combined (never split);
  - **projected per-side n = 0.45 × combined** (R3 Q4: the above side is the smaller one);
  - n unsettled, n with no qualifying minute, n capped, n supply-flagged.
- **SOL buckets (R3 Q6):** tokens in [0.5T, 2T] at $1M by SOLUSD at the peak hour: < $90.5, between, > $110.5. Same for the strict bounds.
- **Two-list counts (R3 Q5):** in [0.5T, 2T] at $1M by *screened* peak: n(A), n(B), n(A∩B), coverage, Chapman N̂. Overall and per creation month.
- **Probe-window coverage** against the on-chain list (§1.6).
- **No below/above split, no histogram, no ratio.**
- The [0.5T, 2T] count at $1M drives §1.4. The projected per-side n drives the §6.2 fallback.

## 9. Robustness (all reported; none chosen after results)
- Peak: hourly high; hourly close.
- Settled rule: 7 d, 30 d.
- Fit window: ±0.45, ±0.8.
- Bin width: 0.025, 0.10.
- Excluded window: [−0.10, +0.10), [−0.20, +0.15).
- Polynomial order: 2, 4.
- Drop supply-flagged tokens.
- Fee-band dummies (9,820 SOL band at SOL p05–p95).
- Megafilter-found tokens only; trades-only tokens.
- Strict clean subsample.
- Each cohort month.
- Secondary DEX cohort, if run.

## 10. Presentation (fixed now so the result can't shape it)
- **Chart 1:** bars of peak market cap for **$300k–$3M** on a log axis, with the counterfactual line and its bootstrap CI band, and a vertical line at $1M. The excess is shaded. The title states the finding, e.g. "Tokens are W× more likely to **peak just below** $1M than the curve predicts" or "No wall at $1M".
- **Chart 2:** placebo strip of z, or W with CI, with $1M highlighted and its rank shown.
- **Live "near a wall" list:** tokens now within 10% below $1M, $500k, $5M or $10M, each with the historical pass-through rate and its Wilson CI, labelled "base rate, not a forecast, not advice". A static fallback is used if the key is missing.
- "Data by CoinGecko API" attribution on every data view; the endpoint is named under each chart.
- The coverage wording rule (§1.1) applies to every claim about "tokens".

## Deviations from FABLE R3 (made before the tag)
1. Added the **strict clean bounds** ($81.87 / $122.14) as a named check, because of the synthetic finding in §7. R3's bounds still decide the headline.
2. Added the **on-chain migration list** for the three probe windows as a descriptive third-list coverage check (§1.6). The migration account is now known, which R3 listed as unverified.
3. Made R3's stopping rule for minute sampling concrete with explicit caps: 15,000 minutes, a projected total of 140k, and a wall-clock limit (§1.5). Pool discovery suggests about 13–16k cohort pools, so the 80k screen cap alone would never bind.
4. Pass-through uses T·e^{−0.10} (0.905T), not 0.9T, so the level aligns with bin edges.
5. Defined "USD wall" and "SOL wall" for the attribution headlines (§7).

## Amendment v1.1 (9 Dec 2026, written before the screen and blinded count; no peaks, histograms or ratios on real data have been computed)

Reason: the completeness probe (`notes/STATUS.md`) found megafilter returned **0 of 79** on-chain pump.fun→PumpSwap migrations in three fixed 3-hour windows. None of the 79 appear anywhere in megafilter's whole Aug–Oct list of 6,074 PumpSwap pools. CoinGecko knows all 79 as `pumpswap` pools (`pools/multi`), with creation times within ±10 s of the block time, and serves their OHLCV.

### A1. Clean-subsample "Reverse" (amends §7)
The tagged R3 bounds (SOL < $90.5 or > $110.5) still decide the clean-subsample headline. A **"Reverse"** verdict on the clean subsample is reported only if it **also** holds under the strict bounds ($81.87 / $122.14). Otherwise that clean-subsample result is reported as **"not separable"**. Code: `estimator.clean_subsample_verdict`.

### A2. Primary cohort = complete on-chain graduate list (amends §1.1, §1.4, §1.6, §8)

**Primary cohort:**
- **Every pump.fun→PumpSwap migration** with block time in **1 Aug – 31 Oct 2026 UTC**, i.e. every successful transaction containing the pump program's `migrate` instruction (discriminator `9beae792ec9ea21e`).
- Found by walking `getSignaturesForAddress` on the migration account **`39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg`** (= pump `Global.withdraw_authority`, a writable account in every `migrate`), then `getTransaction` for each successful signature, top-level and inner instructions.
- Pool = `migrate` account #9 (the PumpSwap pool); token = account #2 (mint); creation time = block time; one pool per mint, the first migration.
- **Priced via CoinGecko** pool OHLCV exactly as in §3. Migration pools that CoinGecko doesn't know or price are counted and reported, and excluded.

**Validation (pre-stated):** the list must reproduce the three probe windows exactly (18, 19 and 42 migrations). Any mismatch is reported.

**RPC cost and rate:**
- About 1,500 signatures per day on the migration account. Per day: 2 signature pages, about 1,400 `getTransaction` calls and about 25 slot-search calls, so about **1,430 RPC calls per day** and **about 130,000 for the 92 days**.
- Rate: public mainnet-beta RPC at ≤ 4 requests/s (its per-method limit is about 40 per 10 s), giving roughly 9–10 h. If `SOLANA_RPC_URL` (a free-plan key) is set in `.env`, the client switches to it at ≤ 8 requests/s, below free-plan limits of 10–15 RPS. The endpoint URL is never printed or logged.
- 429 responses are counted and backed off.
- **Resumable per UTC day:** `data/raw/onchain_migrations/YYYY-MM-DD.parquet` plus a stats `.json` per day. Script: `scripts/onchain_cohort.py`. No CoinGecko calls.

**Secondary / coverage check:** the v1 union (trade-minute sampling ∪ megafilter) is no longer the cohort. It becomes a **coverage check against a complete list**. Among on-chain cohort tokens with **screened** peak in [0.5T, 2T] at $1M, report the share found by trades, by megafilter and by the union, overall and per creation month. The Chapman two-list figures are still printed, but the direct shares replace them as the coverage measure. Robustness "W for union-found tokens" is kept. Union pools that are not migration pools (e.g. user-created PumpSwap pools) are **not** screened.

**Fallback (pre-stated):**
- If the on-chain list is **not complete** at **10 Dec 2026 00:01 UTC**, meaning any of the 92 day files is missing or errored, the screen and blinded count run on the **v1 union exactly as tagged in prereg-v1**, and the output says so.
- `scripts/blinded_count.py` makes this choice mechanically at start and writes `cohort_source` into its output.

**Extension rule (§1.4) under A2:** extra months use the on-chain list for that month if it can be completed before its screen starts; otherwise the union for that month. The source is reported per month.

**Unchanged:** everything else, including the call budget (≤ 150k CoinGecko calls, ≤ 180 RPM), the snapshot rule, the estimator, thresholds, verdicts and presentation.

## Amendment v1.2 (9 Dec 2026, ~06:00 UTC; written before the screen and blinded count; still no peaks, histograms or ratios on real data)

### A3. Enumeration fix: pump.fun has two migration instructions (amends A2)
**What was wrong.** A2's parser recognised only `migrate` (discriminator `9beae792ec9ea21e`). In Aug–Oct 2026 nearly all graduations use **`migrate_v2`** (`bbcb121fceedfe29` = sha256("global:migrate_v2")[:8]). This was found by a sanity check against the union cohort. On 1 and 4 Aug the v1.1 parser found 81 and 55 graduations, while the union alone held 178 and 232 pump-mint PumpSwap pools created those days (162 and 220 not on the list).
- Spot check of the missing pools: one was a `MigrateV2` graduation, one a PumpSwap pool created directly by a user (`CreatePool`, not a graduation), and two had creation history too long to reach.
- In a sample of 120 successful transactions on `39azUY…` (4 Aug): 117 were `MigrateV2`, 2 were `Migrate`, and 1 was other.
- The Block (29 Jul 2026) reports a jump in pump.fun's graduation rate after its "BOOST" launch change. The timing fits a new migration path.

**Fix.**
- A migration is any successful transaction containing a pump-program instruction with either discriminator, as a top-level instruction or a CPI, whose account #1 is `39azUY…`.
- In both layouts the mint is account #2. The pool is the account immediately after the PumpSwap program id: #9 for `migrate`, #10 for `migrate_v2`.
- Tests are in `tests/test_sources.py`, and the parser was checked on one real transaction of each kind. The signature walk is unchanged: `39azUY…` is account #1 in both instructions.
- Every day is re-run with this parser. Day files record `parser = "v1.2"` and counts by instruction. Files from the v1.1 parser are kept aside in `data/raw/onchain_migrations_parser_v1_0/` and are not used.

**Validation (replaces A2's 18/19/42 check).** Those three numbers came from the v1.1 parser, so they were undercounts and cannot validate completeness. Instead:
- (i) Report the v1.2 counts for the same three windows.
- (ii) For 1 Aug and 4 Aug, every union pump-mint PumpSwap pool missing from the v1.2 list is checked on-chain, up to 20 per day. A missing pool whose creation transaction is a `migrate` or `migrate_v2` counts as an enumeration failure and is reported.

**RPC cost.** About 1,850 requests per day (about 1,800 `getTransaction` plus signature pages), so about 170,000 for 92 days on the Helius free plan (1 credit each; plan cap 1M/month; run cap 500k). The run takes about 10 h at about 290 requests/min.

**Fallback unchanged.** If the v1.2 list is not complete at 10 Dec 00:01 UTC, the v1 union is used as tagged.

### A4. Screen budget for the larger cohort: raised screen cap plus a hash subsample (amends §1.5; decided by Nat, 9 Dec)
**Why.** With `migrate_v2`, the on-chain list will hold roughly 120k–165k graduates, against the §1.5 screen cap of 80,000. Screening in creation order would silently drop the later months and narrow the SOL range that §7 relies on.

**Budget (total unchanged: ≤ 150,000 CoinGecko calls, hard; ≤ 180 RPM):**

| Step | Calls |
|---|---|
| Discovery (megafilter, trade minutes, `pools/multi`; already spent) | ≈ 6,000 |
| **Daily OHLCV screen** | **cap 105,000** (was 80,000) |
| Hourly and minute fine pulls (screened ≥ $250k) | ≤ 30,000 (unchanged) |
| SOL price, key checks | < 100 |
| Margin | ≈ 9,000 |

**Subsample rule (outcome-blind, deterministic):**
- Let N be the number of graduates in the complete v1.2 on-chain list, with one pool per mint.
- Keep a mint iff u(mint) < p, where u(mint) = the first 64 bits of sha256("rnw-prereg-v1.2:" + mint) / 2^64 and **p = min(1, 100,000 / N)**.
- Kept pools are screened in increasing u. If the screen cap or the total budget binds early, the screened set is still a uniform random sample, and the realised sampling fraction is reported.
- Code: `src/rnw/sampling.py` (tests in `tests/test_sampling.py`), applied in `scripts/blinded_count.py`. The blinded output records N, p and the number sampled.

**Scope:**
- The subsample applies only to the on-chain cohort. The v1 union fallback keeps v1's rules, including the 80,000 cap.
- The coverage check (A2) is computed on the screened subsample.
- Estimates and CIs need no reweighting, because selection is independent of every token attribute. The cluster bootstrap still resamples creation days within the subsample.
- The §1.4 extension rule is effectively moot at this cohort size. It is kept as written.

## Amendment v1.3 (9 Dec 2026, ~10:15 UTC; written before the screen and blinded count; still no peaks, histograms or ratios on real data)

### A5. Start time of the screen / blinded count (amends A2's fallback and §8 timing)
**Why.** A local network outage (about 07:25–08:40 UTC, 9 Dec) delayed the v1.2 on-chain enumeration. Under A2 the count would start at 00:01 UTC and fall back to the v1 union if any day file were missing then. A transient outage should not decide the cohort source.

**Rule:**
- The screen and blinded count start at the **later** of:
  - (a) **10 Dec 2026 00:01 UTC**, and
  - (b) the moment all 92 on-chain day files (1 Aug – 31 Oct 2026) exist with `parser == "v1.2"`.
- The waiter waits no later than **10 Dec 2026 12:00 UTC**. Only if the on-chain list is still incomplete then does the count start on the **v1 union**, exactly as tagged in prereg-v1, and the output says so.
- The 40-day settled rule (§1.3) sets only the earliest snapshot, so a later start is allowed. Each token's snapshot time is recorded as before.

**Implementation:**
- `src/rnw/schedule.py` (`decide`, `missing_days`), tested in `tests/test_schedule.py`.
- The queued starter `scripts/wait_and_run_blinded.py` polls every 60 s and calls `blinded_count.py --cohort onchain|union`. `blinded_count.py` records the cohort source.

### A6. Crash watcher for the enumeration (operational; no change to any rule)
`scripts/onchain_watchdog.py` restarts `onchain_cohort.py` if it exits before all 92 day files exist. It waits until the RPC answers, resumes from saved day files, allows at most 5 restarts, and logs each restart in `notes/STATUS.md`.

## Amendment v1.4 (11 Dec 2026; written after the blinded count started and before any peak, histogram or ratio on real data was opened)

**What had been seen when this was written.** Only the split-free blinded counts that §8 allows:
- Totals and exclusion counts, and symmetric-window counts per threshold. No below/above split, ratio or histogram.
- From the blinded file written at the 150k budget stop (44,190 of 100,020 sampled pools processed), quoted verbatim:
  - `n_fine_pulled` = 14,530;
  - **`n_supply_flagged` = 9,911** (68% of fine-pulled tokens have on-chain supply ≠ 1B by more than 0.1%);
  - **`n_capped` = 747**;
  - `n_no_qualifying_minute` = 92; `n_under_620_sol` = 456; `n_eligible` = 13,979.
- The screen stage logged 32,918 of 100,020 pools at ≥ $250k.
- Also seen: SOL-bucket and coverage counts, and a projection from combined window counts of about 720 tokens per side at $1M. The bound line was added because that projection makes the 'Myth' rule hard to meet. It was chosen knowing sample size, not direction.
- The final blinded file had not been written when this was tagged (the fine stage was still running), so the counts above are from the 150k-stop file.
- `data/derived/peaks_blind.parquet` has not been opened, and `scripts/build_results.py` has not been run.

### A7. Everything pre-registered but not yet implemented, now in code (no rule changes)
All of these are in `src/rnw/robustness.py` and `results.build`, tested on synthetic data in `tests/test_robustness.py`. Each is stored as `R["robustness"][name] = {W, ci, n_min_side}`, or `{error}` / `{not_run}`, at $1M. Every robustness run uses B = 2,000 bootstrap draws, the same as the primary.

**Guard (added here, design-only, motivated by synthetic data): any run added in v1.4 is reported as 'not estimable' if fewer than 3 un-dummied bins remain on either side of its level. By this rule $2M (8/1) and $3M (0/5) are not estimable; the 'other round' tier is $2.5M alone.**
The guard covers every §9 run, the tier levels and the level scan. The tagged analyses are unaffected: the primary has 8/8 un-dummied bins, $500k and $5M 5/8, $10M 8/8.

**§9 robustness runs:**
- Peak = hourly high; peak = hourly close (eligibility re-evaluated with that peak). Tokens with no qualifying minute (`n_no_qualifying_minute`) have no primary peak but do have an hourly high, so they enter the hourly-high run.
- Settled rule 7 d and 30 d.
- Fit window ±0.45 and ±0.8. At $1M the ±0.8 run keeps exactly the primary's un-dummied bins (8/8): the extra bins fall inside the $500k and $2M excluded windows and are dummied. It will therefore print numbers identical to the primary.
- Bin width 0.025 and 0.10.
- Excluded window [−0.10, +0.10) and [−0.20, +0.15). The alternative window is applied to all round levels' windows (§5.2 fixes the others at [−0.15, +0.10) only for the primary).
- Polynomial order 2 and 4.
- Drop supply-flagged tokens.
- **Fee-band dummies:** the 9,820 SOL tier mapped to USD at the §7 Aug–Oct hourly SOL p05–p95 ($73.65–$120.62, i.e. $723k–$1.18M; 11 of 24 bins, as §4.3 states).
- Screener-found tokens only; trade-sampling-only tokens; tokens found by trades or the screener (union_found; v1.1 A2 says this subsample "is kept").
- Strict clean subsample.
- Each cohort month.
- The secondary DEX cohort is `not_run`.

**§5.6 roundness tiers:** inverse-variance pooled ln W, using the bootstrap SE of ln W, for four tiers:
- 10^k ($1M, $10M);
- 5×10^k ($500k, $5M);
- other round ($2.5M alone after the guard; $2M and $3M are not estimable);
- not round (the counted placebos).

**§5.7 density test:** McCrary (2008) at ln $1M, with bin 0.05, bandwidth 0.30, local linear fit and a triangular kernel. It is reported as the density ratio f(c−)/f(c+) with a 95% CI (stored under the key `W`, but it is not the headline W). Its standard error assumes independent tokens (no clustering by creation day). The method was left open in §5.7 ("whichever installs"), and these parameters are fixed here.

### A8. Named checks and a bound line (readings, not new tests)
- **`check_nominal_1B_supply`:** W with market cap = price × 1,000,000,000 instead of on-chain supply. This addresses the 68% supply-flag rate.
- **`check_drop_capped`:** W without the tokens whose minute search hit the 8-hour cap.
- **Bound line:** every headline gets a second line read from the pre-registered 95% CI. It is keyed on the interval, with lo floored and hi ceiled to 2 decimals, and {where} names which W ("$1M", or the pooled levels when the pooled estimate leads):
  - hi < 1: "At {where}, the 95% interval ({lo}–{hi}×) rules out any wall."
  - lo > 1: "At {where}, the 95% interval puts the wall between {lo}× and {hi}×."
  - otherwise: "At {where}, the data rule out a wall larger than {hi}× and a reverse effect below {lo}× (95% interval)."

  No new test or verdict.

### A9. Descriptive level scan
W and 95% CI at every 0.05 ln step, on a grid anchored at $1M, plus every round level. It runs from the first level whose fit window lies wholly above the data floor (floor × e^0.6) up to $12M, with B = max(500, B/4) (500 at B = 2,000; the same default in `results.build` and `scripts/build_results.py`). It is stored as `R["level_scan"]` with `descriptive: true` and drawn as one curve. **No verdict attaches to it**, and it does not replace the placebo rank (§5.5).

### A10. Reporting rules, fixed before any peak is opened
- The primary stays as tagged. If the verdict word under check_nominal_1B_supply or check_drop_capped differs from the primary's, both are printed on the home page. (The check's verdict uses the §6.2 rules; its z is ranked against the primary's counted placebos.)
- Any robustness row with fewer than 100 tokens per side is shown as 'too few tokens' (the §5.5 rule).
- The Robustness page ends with one fixed sentence: 'k of m estimable runs have a CI containing the primary W.' The m runs are the $1M runs in `R["robustness"]` that have a CI and at least 100 tokens per side. Tiers and the density ratio are excluded because they measure other quantities. The ±0.8 run is excluded from m because it is identical to the primary by construction.
- The distribution of supply/1e9 among flagged tokens is reported (descriptive).
- union_found run (found by trades or megafilter), as kept by v1.1 A2, is now coded.
- Tier CIs treat levels as independent; placebo levels share tokens, so those CIs are too narrow.
- **Hero chart:** a dot plot of the Chart 1 bin counts, using the same bins as Chart 1 (0.05 ln bins anchored at $1M, $300k–$3M, log axis).
  - Each token is one dot stacked in its bin, with a line at $1M and the fitted counterfactual curve over it.
  - Caption: "Each dot is a token that peaked here." It carries the verdict and the bound line.
  - It is built from bin counts only; no per-token data is published.

**Unchanged:** cohort, sample, screen, peak definition, estimator, primary test, family, verdict rules, attribution and presentation rules.

## Deviations after the tag
- Amendments v1.1, v1.2, v1.3 and v1.4 above.
- **CoinGecko call cap 150,000 → 215,000 (11 Dec 2026, about 05:15 TH; Nat's decision; operational).** §1.5 called the 150k total "hard".
  - The screen passed 32,918 pools at ≥ $250k, against about 5k assumed when the fine-pull line (≤ 30,000 calls) was set. v1.2 A4 enlarged the cohort but did not rescale that line.
  - The code's stop at 150,000 ended the first run partway through the fine stage (logged "STOP budget"). The run restarted with the cap at 215,000 and reused all cached data (24 extra calls).
  - No analysis rule changed. RPM stayed ≤ 180. Details are in `notes/STATUS.md`.
- Headline display (11 Dec, after results). The code mapped 'neither' to the title 'The $1M Wall Is a Myth' and a sentence saying the excess 'vanishes'. Line 8 reserves that title for the Myth verdict; the verdict is Weak wall, and the clean-subsample result is 'Not enough tokens to tell'. The page leads with the primary verdict and quotes the §7 headline verbatim. aggregates.json is unchanged. §5.4's 1% rule was applied per run: 'drop supply-flagged' is reported as failed.
