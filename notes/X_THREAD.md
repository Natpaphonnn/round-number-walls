# X post + thread draft (post from Nat's account after submission)
Post 1 adapts FABLE's reviewed X post (results review Q2) to fit 280 characters with the @coingecko_api and @superteam tags; it is no longer verbatim. Attach `docs/screenshots/01_headline.png` to post 1 and `03_placebos.png` to post 3. Fill the live-app link after deploy. Each post is ≤ 280 characters (URLs count as 23; checked by tests/test_readme.py).

**1/5** (the X post)
Do Solana tokens peak just below $1M? Test fixed in advance, run on 100k pump.fun graduates with @coingecko_api minute data: a weak wall. 1.19× more peaks just under $1M than expected (CI 1.08–1.31), not visible with hourly peaks. 94% that reached $905k passed $1M. @superteam

**2/5**
Why not just compare below vs above $1M? Market caps fall steeply, so there are always more tokens just below ANY level.

So we fit a smooth curve away from $1M and compare against that. 1 = no wall. At $1M: 1.19×, about 205 extra peaks below, almost no hole above.

**3/5**
Is $1M special? Same test at 13 ordinary levels: $1M ranks first of 14. But 4 placebo intervals also exclude 1, so read the rank, not the CI.

$500k shows the same 1.19×. $5M and $10M show nothing.

**4/5**
$1M was also ≈ 10,000 SOL. At 10,000 SOL: no excess (1.04×). Where the two were far apart, too few tokens to tell (1.08×, 0.93–1.25), so the pre-registered attribution headline is "The $1M wall is a myth".

**5/5**
Every rule was git-tagged before any peak was opened; deviations are in the README. Cohort from Solana RPC, peaks from CoinGecko OHLCV.

Live app: {{LIVE_URL}}
Code + pre-registration: https://github.com/Natpaphonnn/round-number-walls

Data by CoinGecko API. Not financial advice.
