# X post + thread draft (post from Nat's account after submission)
Post 1 is FABLE's reviewed text (results review Q2), verbatim. Attach `docs/screenshots/01_headline.png` to post 1 and `03_placebos.png` to post 3. Fill the two links after deploy. Each post is ≤ 280 characters.

**1/5** (the X post)
Do Solana tokens peak just below $1M? We fixed the test in advance, then checked 100k pump.fun graduates with CoinGecko minute data. Result: a weak wall. 1.19× more peaks just under $1M than expected (CI 1.08–1.31), not visible with hourly peaks. 94% still pass $1M.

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
