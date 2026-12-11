# Submission text (CoinGecko × Superteam "Long Tail", Analytics track)
Text from FABLE's results review (Q2), verbatim. The form's exact field names have not been checked here, so map these blocks onto the fields when filling it in.

## Project name
The $1M Wall

## One-line pitch
Do Solana tokens really peak just below $1M? We checked 100,000 pump.fun graduates against a plan fixed in advance: a small bump, not a wall.

## Summary
We fixed the test in advance, then priced 99,998 pump.fun graduates from Aug–Oct 2026 using CoinGecko minute data. Verdict: weak wall. Tokens were 1.19× more likely to peak just below $1M than a smooth curve predicts (95% CI 1.08–1.31; 914 against 652 tokens), ranking first against 13 placebo levels. $500k shows the same (1.19×); $5M and $10M show nothing. The effect is small: 94.3% of tokens that reached $905k went on past $1M, against 95.1% expected. It is also fragile. It appears with the pre-registered peak (highest traded minute close) but not with hourly highs (1.06×, 0.97–1.15) or hourly closes (0.89×, 0.75–1.04). There is no excess at 10,000 SOL (1.04×). The subsample meant to separate $1M from 10,000 SOL was too small to confirm it (1.08×, 0.93–1.25), so the pre-registered attribution headline is "The $1M wall is a myth". Four of 13 placebo intervals exclude 1. One robustness run (dropping supply-flagged tokens) failed the pre-set bootstrap rule (1.4% bad draws) and is reported as failed; with nominal 1B supply the ratio is 1.13× (1.03–1.24).

## X post
Do Solana tokens peak just below $1M? We fixed the test in advance, then checked 100k pump.fun graduates with CoinGecko minute data. Result: a weak wall. 1.19× more peaks just under $1M than expected (CI 1.08–1.31), not visible with hourly peaks. 94% still pass $1M.

## Links
- Repo and pre-registration: https://github.com/Natpaphonnn/round-number-walls (tags `prereg-v1` … `prereg-v1.4`)
- Live app: (after deploy)
