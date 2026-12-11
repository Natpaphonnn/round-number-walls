# Demo script: The $1M Wall (2:55)
Recorded lines, as used in `scripts/record_demo.py` (the clip and `voiceover_script.txt` in `notes/release_assets/`). Numbers are the reviewed ones from the single pre-registered run.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:15 | App home, top | "Traders say Solana memecoins peak just below a million dollars. Does that wall exist? I tested it on about 100,000 pump.fun tokens that graduated to PumpSwap from August to October 2026, with every rule fixed in advance." |
| 0:15–0:40 | Verdict, bound line, §7 box, Limits | "Verdict: weak wall. Tokens were 1.19 times more likely to peak just below $1M than a smooth curve predicts, with a 95% interval of 1.08 to 1.31. The pre-registered attribution headline still reads 'The $1M wall is a myth': where $1M and 10,000 SOL are far apart, there were too few tokens to tell." |
| 0:40–1:10 | Chart 1: bars, curve, shaded excess | "Grey bars show where each token's all-time high landed, in 5% bins from $300k to $3M. The line is a smooth curve fitted away from $1M. The orange is the extra just under $1M: about 205 tokens, with almost no matching hole above. Market caps fall steeply, so the raw ratio overstates it; the normalised ratio corrects for that." |
| 1:10–1:35 | Placebo check | "Any method can find a bump somewhere, so I ran the same test at 13 ordinary levels. $1M ranks first of 14. Four placebo intervals also exclude 1, so the rank is the safer reading. $500k shows the same 1.19; $5M and $10M show nothing." |
| 1:35–1:55 | USD vs SOL | "$1M was also about 10,000 SOL. At 10,000 SOL there is no excess: 1.04. And the bump shows only with the minute-level peak, not with hourly highs or hourly closes." |
| 1:55–2:20 | Near a wall (live), then Check a token | "This page is live from the CoinGecko API: tokens right now within 10% below a wall, next to the cohort base rate. 94% of cohort tokens that reached $905k went on past $1M, against 95% expected. A base rate, not a forecast, not advice. You can also check any mint." |
| 2:20–2:45 | Method & limitations | "Every rule was pre-registered and git-tagged before any peak was opened, and every deviation is listed. The cohort comes from Solana: every pump.fun migrate instruction, read over RPC. Supply comes from getTokenSupply. Prices come from CoinGecko's on-chain OHLCV, down to the minute." |
| 2:45–2:55 | Home, bottom strip | "The $1M Wall. Data by CoinGecko API. Code and pre-registration are linked here." |

Recording tips:
- 1280×800 window, browser zoom 110%, sidebar open.
- Do one dry run first so the live page is cached (no spinner on camera).
- If the live page shows the static fallback, the key has expired. Say "live data off; here's the base rate" and move on.
