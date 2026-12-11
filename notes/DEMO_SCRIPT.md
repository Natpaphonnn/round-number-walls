# Demo script (≤ 3 min) — "The $1M Wall"
Based on FABLE R2 A3 (name, pitch, editorial look, "Is a Myth" title if null) and B8 (Chart 1, Chart 2, live near-a-wall list with Wilson-CI pass-through, "base rate, not a forecast, not advice").
`{{RESULT_x}}` slots are filled from `results/aggregates.json` after the analysis. Record on the deployed app, not localhost; the SYNTHETIC banner must be gone.

| Time | Screen | Say (roughly) |
|---|---|---|
| 0:00–0:15 | App home, top | "Every memecoin trader knows the folklore: tokens peak just below a million dollars. Does that wall exist? I tested it on every pump.fun token that graduated to PumpSwap in August to October 2026." |
| 0:15–0:40 | The big number + headline sentence | "Verdict: weak wall. Tokens were 1.19 times more likely to peak just below $1M than a smooth curve predicts, with a 95% interval of 1.08 to 1.31. That number is the *normalised* wall ratio: 1 means no wall. It is not the raw ratio. Market caps fall steeply, so even with no wall you'd see about 20% more tokens just below any level than just above it." |
| 0:40–1:10 | Chart 1: hover the bars, the curve, the shaded excess | "Grey bars: where each token's all-time high landed, in 5% bins, from $300k to $3M. The black line is a smooth curve fitted *away* from $1M, with its bootstrap band. The orange is the extra just under $1M: about 205 tokens, with almost no matching hole above." |
| 1:10–1:35 | Placebo check (Chart 2) | "Any method can find a bump somewhere, so I ran the same estimator at 13 ordinary levels. $1M ranks first of 14. Four placebo intervals also exclude 1, so the rank is the safer reading." |
| 1:35–1:55 | USD vs SOL | "$1M was also about 10,000 SOL. SOL moved enough to check which number traders anchor on. There is no excess at 10,000 SOL, 1.04 times. Where $1M and 10,000 SOL are far apart, the sample was too small to tell: 1.08, from 0.93 to 1.25. So the pre-registered attribution headline reads 'The $1M wall is a myth'. And the bump shows only with the minute-level peak, not with hourly highs or closes." |
| 1:55–2:20 | Near a wall (live), then Check a token | "This is live from the CoinGecko API: tokens right now within 10% below a wall, next to the historical pass-through rate, 94% at $1M, against 95% expected. A base rate, not a forecast, not advice. You can also paste any mint address." |
| 2:20–2:45 | Method & limitations, then GitHub tags | "Every rule was pre-registered and tagged on GitHub before I looked at a single peak: the cohort, the peak definition, the verdict words. The cohort comes straight from Solana: every pump.fun migrate instruction, read over RPC. Supply comes from getTokenSupply. Prices come from CoinGecko's on-chain OHLCV, down to the minute." |
| 2:45–3:00 | Home, bottom strip | "The $1M Wall. Data by CoinGecko API. Code and pre-registration are linked here." |

Recording tips:
- 1280×800 window, browser zoom 110%, sidebar open.
- Do one dry run first so the live page is cached (no spinner on camera).
- If the live page shows the static fallback, the key has expired. Say "live data off; here's the base rate" and move on.
