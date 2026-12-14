# Superteam submission form: The $1M Wall (CoinGecko × Superteam "Long Tail", Analytics track)
Ready-to-paste text for each field. Numbers are the reviewed ones (FABLE results review, 11 Dec) from the single pre-registered run (commit `7267ee5`).

## 1. Link to Your Submission *
https://round-number-walls.streamlit.app

## 2. Tweet Link
https://x.com/natpaphon_nat/status/2132373683868246466

## 3. Public GitHub repository *
https://github.com/Natpaphonnn/round-number-walls

## 4. Demo video ≤ 3 min *
https://youtu.be/090N8ltPUr4 (notes/release_assets/demo_clip_voice.mp4, 2:55)

## 5. Project name + one-line pitch *
The $1M Wall: Do pump.fun tokens top out just under $1M? A little. About 205 more tokens peaked just under $1M than the trend predicts. But 94.3% of tokens that reached $905k still went past $1M; 95.1% were expected to. One test, fixed in advance, on 100,000 Solana tokens.

## 6. CoinGecko API role *
CoinGecko data is the measurement itself. We priced 99,998 pump.fun graduates (Aug–Oct 2026) from CoinGecko's on-chain pool OHLCV. Daily candles screen every pool. For tokens that traded above $250k, a branch-and-bound search over hourly and minute candles finds the highest 1-minute close with at least $500 traded. That peak, times on-chain supply, is each token's peak market cap. Hourly SOL/USD from /coins/solana/market_chart/range converts each peak to SOL, which lets us test $1M against 10,000 SOL. The megafilter screener and trade-history sampling serve as coverage checks. In the app, megafilter lists tokens near a round level right now, and /onchain/networks/solana/tokens/{mint} powers "Check a token". In total the analysis used 205,113 calls, all logged. Only derived aggregates are committed, never raw CoinGecko data.

## 7. Solana use *
The cohort comes straight from Solana. We read every pump.fun migrate and migrate_v2 instruction from 1 Aug to 31 Oct 2026 over RPC (getSignaturesForAddress and getTransaction on the migration account). That gives each graduate's mint and PumpSwap pool: 102,544 graduations, of which a fixed hash subsample of 100,020 was priced. Market cap uses each token's total supply from RPC getTokenSupply, not an assumed 1B. 22,539 fine-pulled tokens differ from 1B by more than 0.1%; almost all are below 1B (median 0.995B). The analysis is repeated in SOL terms (10,000 SOL), and the live "Check a token" page reads supply over RPC.

## 8. Team X handles *
@natpaphon_nat

## 9. Feedback
- Minute-level pool OHLCV let us define the peak as a traded close with a volume floor. The result depends on that definition: 1.19× with minute closes, 1.06× with hourly highs, 0.89× with hourly closes. We can't say candle size alone causes the difference.
- The megafilter screener is great for live lists but is not a historical index: it found only about 6% of the on-chain graduates whose screened peak fell between $500k and $2M. A way to list pools by DEX and creation date would make cohort studies easier.
- Pool OHLCV gives prices but not supply, so every market cap needed a Solana RPC call. A supply field on on-chain token or pool endpoints would help.
- A small number of pools (22 of 100,020) returned no daily data.

## 10. Anything Else
- **Voice-over:** Voice-over is AI-generated (ElevenLabs voice library); script written for this project.
- **AI assistance:** AI coding agents (Claude Code) wrote the code, the pre-registration text and these write-ups, and an AI reviewer checked the plan and the results. Nat set the question and made the decisions. All results come from the code in this repo.
- **Pre-registration:** the analysis was pre-registered and git-tagged (prereg-v1 to prereg-v1.4) before any peak was opened. All results in the app, README and video come from one run of that analysis; cohort and call counts come from the logged data collection.
- **Deviations:** listed in the README and notes/prereg.md:
  - the CoinGecko call cap was raised from 150k to 215k mid-run;
  - the automatic headline display was replaced by the primary verdict plus the verbatim pre-registered headline;
  - one robustness run failed the pre-set bootstrap rule and is reported as failed.
- **The result:** a weak wall. It is small (94.3% of tokens that reached $905k went on past $1M, against 95.1% expected). It shows with minute peaks but not with hourly ones, and the test that separates $1M from 10,000 SOL had too few tokens to tell.
- This is a separate, unrelated entry from my Trading-track project. Not financial advice.
