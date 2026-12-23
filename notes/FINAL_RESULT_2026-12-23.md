# Final result: The $1M Wall (CoinGecko × Superteam "Long Tail", Analytics, Data & Media)

## Result
Winners were announced on 22 Dec 2026. We did not place in the top 3.
- 1st Geofrey
- 2nd Tarik Temur
- 3rd Cucu Cahman Gantina

The track had 907 submissions. We submitted on 14 Dec 2026, 14:19 Thailand time (see notes/SUBMITTED_2026-12-14.md). Judging is over and the push freeze is lifted.

## Links
- App: https://round-number-walls.streamlit.app
- Repo: https://github.com/Natpaphonnn/round-number-walls
- X post: https://x.com/natpaphon_nat/status/2132373683868246466
- Demo clip (2:55): https://youtu.be/090N8ltPUr4

## What worked
- **Pre-registration.** Every rule was git-tagged (prereg-v1 to v1.4) before any peak was opened. There was one run, and every deviation is listed. The result could be stated without hedging about what was decided after seeing the data.
- **Honest framing of a small result.** The headline says "a little": 1.19×, but 94.3% of tokens still went past $1M against 95.1% expected. The fragility (minute peaks only; no excess at 10,000 SOL) is shown on the home page, not hidden in the appendix.
- **Safe data handling.** Only derived aggregates were committed. A pre-push check ran before every push, and the API key never entered the repo, logs or video. The aggregates hash did not change from the single run to the end.
- **A plain app.** It asks one question and gives one answer, with a level picker to try other prices. The live page (megafilter) and "Check a token" show the CoinGecko API in use.
- **A reproducible demo.** The recorder makes each page change in the pause before the voice-over talks about it, and the captions are timed to word timings.

## What to do differently next time
- **Pick a question with a clearer payoff.** A careful but weak, fragile result is hard to make stand out among 907 entries. Next time, weigh how visible and useful the answer will be before committing to the question.
- **Lock the story and demo earlier.** The redesign, voice-over and several demo re-records all landed in the last days. Next time, record the voice first and build scene timing around it from day one.
- **Check recordings frame by frame early.** A silent no-op scroll (Streamlit scrolls an inner container, not the window) went unnoticed through several clips. Assert where each scripted action lands, and look at stills at every scene start.
- **Budget API calls up front.** The CoinGecko call cap had to be raised mid-run (150k to 215k; 205,113 calls used). Next time, estimate cost from a pilot before fixing the plan.
- **Share during the build, not only at submission.** The X thread went out at submission. Posting early findings would have built an audience before judging.

## From notes/postsubmit_ideas.md
No ideas were recorded during the freeze; the file held only the freeze notice and has been removed.

## API key: where it is used (file names only)
- Local key files (gitignored, not opened): `.env`. The deployed app reads COINGECKO_API_KEY from Streamlit Cloud → app Settings → Secrets.
- Code that reads it: `src/rnw/config.py` (from the environment or `.env`) and `src/rnw/live.py` (Streamlit secrets, then the environment). The CoinGecko client `src/rnw/cg.py` sends it.
- Callers: `app/streamlit_app.py` (live page and Check a token), `scripts/discover.py`, `scripts/blinded_count.py`, `scripts/completeness_probe.py`, `scripts/fetch_solusd.py`, and `scripts/record_demo.py`, which passes it to its child Streamlit process only.
- The sister Trading-track project may use the same key: this project kept to ≤200 requests per minute because a key was shared with it. Check that project before revoking.
