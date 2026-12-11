# X post + thread draft (post from Nat's account after submission)
Post 1 uses the app's headline question and deck (12 Dec redesign), with the @coingecko_api and @superteam tags. Attach `docs/screenshots/01_headline.png` to post 1 and `03_every_test.png` to post 3. Each post is ≤ 280 characters (URLs count as 23; checked by tests/test_readme.py).

**1/5** (the X post)
Do pump.fun tokens top out just under $1M?

A little. About 205 more tokens peaked just under $1M than the trend predicts. But 94.3% of tokens that reached $905k still went past $1M; 95.1% were expected to.

One test, fixed in advance. 100k tokens, @coingecko_api data. @superteam

**2/5**
Why not just compare below vs above $1M? Market caps fall steeply, so there are always more tokens just below ANY level.

So we fit a smooth curve away from $1M and compare against that. 1 = no wall. At $1M: 1.19×, about 205 extra peaks below, almost no hole above.

**3/5**
Is $1M special? Same test at 13 ordinary levels: $1M ranks first of 14. But ordinary levels bump too: $722k (1.12×) and $7.2M (1.26×), and two dip. Read the rank, not the CI.

$500k shows the same 1.19×. $5M and $10M show none.

**4/5**
$1M was also ≈ 10,000 SOL. At 10,000 SOL: no excess (1.04×). Where the two were far apart, too few tokens to tell (1.08×, 0.93–1.25), so the pre-registered attribution headline is "The $1M wall is a myth".

**5/5**
Every rule was git-tagged before any peak was opened; deviations are in the README. Cohort from Solana RPC, peaks from CoinGecko OHLCV.

Live app: https://round-number-walls.streamlit.app
Code + pre-registration: https://github.com/Natpaphonnn/round-number-walls

Data by CoinGecko API. Not financial advice.
