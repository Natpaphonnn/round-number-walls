# X thread draft (5 posts) — post from Nat's account after submission
Fill the `{{RESULT_x}}` slots from `results/aggregates.json` / the rendered README. Attach `docs/screenshots/01_headline.png` to post 1 and `02_placebos.png` to post 3. Keep each post ≤ 280 characters after filling.

**1/5**
Do Solana memecoins really stall just below $1M?

I checked every pump.fun → PumpSwap graduate from Aug–Oct 2026 ({{RESULT_N_TOKENS}} tokens).

{{RESULT_HEADLINE_SHORT}} 🧱

Built for @coingecko_api × @superteam Long Tail hackathon 👇

**2/5**
The trick: don't compare just-below vs just-above $1M directly. Market caps fall steeply, so there are always ~20% more tokens just below ANY level.

So I fit a smooth curve away from $1M and compare against that. Normalised wall ratio: {{RESULT_W}} (95% CI {{RESULT_CI}}).

**3/5**
Is $1M special, or does every level look like this?

Same test at {{RESULT_N_PLACEBOS}} ordinary levels: $1M ranks #{{RESULT_ZRANK}}.

And since $1M ≈ 10,000 SOL, I used SOL's $54–$124 swing to separate the two: {{RESULT_SOL_SHORT}}

**4/5**
How:
• cohort = every pump.fun `migrate` instruction, read from Solana RPC
• peaks = minute candles from CoinGecko's on-chain OHLCV
• supply = getTokenSupply
• every rule pre-registered and git-tagged before I looked at a single peak

**5/5**
Live app: tokens near a wall right now, with historical pass-through rates (a base rate, not a forecast, not advice), plus a "check a token" box.

{{RESULT_LIVE_URL}}
Code + pre-registration: {{RESULT_REPO_URL}}

Data by CoinGecko API.
