# Prior art: round-number bunching in crypto / memecoin market caps
Step 0 check, 9 Dec 2026, time-boxed to about 20 minutes. Method: 9 web searches. I only read abstracts, listings and search snippets, not full texts. Any figure below that we use later must be checked against the source.

## Verdict
**I found no published study of whether token *market caps* (or memecoin peaks) bunch just below round USD levels such as $1M.** I found nothing that applies a bunching or density-discontinuity estimator to crypto peak market caps, either. The idea is new as far as these searches show. The closest work sits in two separate places that nobody has combined.

## What exists

### 1. Round-number clustering in crypto *prices*, for large liquid coins (academic)
- Urquhart (2017), *Economics Letters* 159:145–148, "Price clustering in Bitcoin". More than 10% of BTC prices end in .00, and returns show no significant pattern after round prices. https://ideas.repec.org/a/eee/ecolet/v159y2017icp145-148.html
- Baig, Blau & Sabah (2019), *Finance Research Letters* 28:337–342. BTC clustering rises with sentiment (Google Trends). https://econpapers.repec.org/RePEc:eee:finlet:v:28:y:2019:i:c:p:337-342
- Hu, McInish, Miller & Zeng (2019), *Finance Research Letters*, "Intraday price behavior of cryptocurrencies". They find clustering and strategic pricing just above or below round numbers, and say negotiation explains it better than psychology. https://digitalcommons.memphis.edu/facpubs/11603
- Fonseca, Pacheco & Lobão (2019), *Review of Behavioral Finance*, "Psychological barriers in the cryptocurrency market". They find barriers in 4 of 6 coins (BTC, DASH, XEM, XRP). https://ideas.repec.org/a/eme/rbfpps/rbf-03-2019-0041.html
- ICIS 2019, Bitcoin exchanges. Barriers at the 1000 and 10000 price levels, with the barrier "jumping" after the all-time high. https://aisel.aisnet.org/icis2019/blockchain_fintech/blockchain_fintech/12
- Quiroga-Garcia et al. (2022), *Finance Research Letters* 47. Clustering in ETH, XRP and LTC. https://ideas.repec.org/a/eee/finlet/v47y2022ipbs1544612322001179.html
- Han (2024), *Journal of Behavioral and Experimental Finance* 41, round-number effects in order books. https://ideas.repec.org/a/eee/beexfi/v41y2024ics221463502400008x.html
- Bloomfield, Chin & Craig, draft on the pull of round-number prices for individual investors (equities). https://cmepr.gmu.edu/wp-content/uploads/2025/02/Bloomfield-Chin-Craig-DRAFT-The-Allure-of-Round-Number-Prices-for-Individual-Investors.pdf

These papers look at the **last digits of individual trade prices** for a few large coins. They do not look at the market-cap level where a token peaks, they do not cover long-tail or new tokens, and they use no bunching estimator with a counterfactual density.

### 2. Memecoin / Pump.fun outcome statistics (industry and preprints)
- Dune counts reported in the press, around 2025: of about 1.8M Pump.fun tokens, only about 96 ever passed $1M market cap and 18 passed $10M. https://cointelegraph.com/news/memecoins-pump-fun-99-percent-fail-launch ; Protos reported 41 tokens holding above $1M for weeks, https://protos.com/?p=72696
- CoinMarketCap Academy, "Meme coin launches at Pump.fun struggle to surpass $1M market cap". This is a headline-level survival count, not a test of the distribution. https://coinmarketcap.com/academy/article/meme-coin-launches-at-pumpfun-struggles-to-surpass-dollar1m-market-cap
- Stepdata Substack on livestream tokens: peak market caps mostly fall between $500K and $2M, about 50 tokens. This is descriptive only, from a small non-random sample. https://stepdata.substack.com/p/pumpfun-livestream-tokens-hype-risk
- CoinGecko research: about 5% of Pump.fun tokens survive past 90 days (survival, not peak levels). https://cryptobriefing.com/pump-fun-token-survival-rate-study/ ; https://www.coingecko.com/research/publications/pump-fun-traders-are-making-a-comeback
- arXiv 2512.11850, Mancino, "The Memecoin Phenomenon". Pump.fun share of Solana mints and DEX activity, Q4 2024. https://arxiv.org/abs/2512.11850v3
- arXiv 2602.14860, predicting which new tokens succeed on Pump.fun. https://arxiv.org/abs/2602.14860
- arXiv 2607.02823, Kamat, survival analysis of Pump.fun graduation (832,941 launches, May–Jun 2026). The later revision re-framed it as an audit of graduation labels. It is about graduation, not post-graduation peaks. https://arxiv.org/abs/2607.02823

These sources count how many tokens pass a milestone. None of them asks whether peaks pile up *just below* a round level compared with a smooth counterfactual.

### 3. Folk wisdom / trading guides (claim stated, never tested)
- Parasol memecoin guide: move take-profits just *below* round market-cap levels because buyers cluster there. No data. https://parasol.so/blog/the-ultimate-guide-to-memecoin-trading
- Coinmonks / Medium guide: round market caps ($100k, $1M, $10M) "attract attention" but are not guaranteed walls. No data. https://medium.com/coinmonks/memecoin-market-cap-the-complete-guide-to-valuation-liquidity-risk-and-trading-decisions-b03faaa16f81
- This is exactly the belief our project tests. It is widely repeated and, as far as these searches found, no one has measured it.

### 4. Method sources (bunching estimation, from economics)
- Kleven (2016), Annual Review of Economics, the bunching review. https://eml.berkeley.edu/~saez/course/kleven_annualreview.pdf
- R package `bunching`, vignette. It warns that **round-number bunching biases estimates upward** when the threshold is itself round, so our placebo thresholds should also be checked against "roundness". https://mirror.linux.duke.edu/cran/web/packages/bunching/vignettes/bunching_examples.pdf
- World Bank Development Impact blog, "Ready, set, bunch". Practical points on bin width and the excluded window. https://blogs.worldbank.org/en/impactevaluations/ready-set-bunch

## How our project differs
1. **Unit of analysis:** each token's *peak* market cap, not trade-price digits. This is the number a trader uses to set a take-profit.
2. **Population:** a recent 2026 cohort of Solana DEX tokens taken from CoinGecko onchain megafilter, not BTC/ETH/XRP.
3. **Method:** a pre-registered bunching estimator (smooth counterfactual on log peak market cap, excess and missing mass, bootstrap CIs), with placebo thresholds, plus a version in SOL so the round number differs.
4. **Supply checked on-chain** with Solana RPC `getTokenSupply`, not assumed to be 1B.
5. **Mechanical confound handled:** the bonding-curve graduation market cap is excluded as a stated band. Reported graduation levels ranged from about $66k to $100k over time, so the exact band must be pinned in the prereg.
6. **A null result is publishable:** the folk claim in section 3 has never been tested, so "the wall is a myth" is still a shareable finding.

## Implications for prereg (to carry into notes/prereg.md)
- Add a "roundness" control. $500k and $5M are also round, and $0.7M and $1.3M are less round. A placebo that is itself round, such as $3M, may show some bunching, so report the placebos by roundness tier.
- The graduation band needs a dated source, because the threshold changed (around $69k earlier, around $66k later in the reports found). This affects the $100k threshold most.
- Survivorship: we only see tokens CoinGecko lists or indexes. This is noted already and goes in the limitations.
