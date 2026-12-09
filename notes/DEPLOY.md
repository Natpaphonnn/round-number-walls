# Deploying the app (for Nat) — Streamlit Community Cloud

The app reads **only committed aggregates** (`results/aggregates.json`; before real results exist, `results_synthetic/aggregates.json`, shown with a yellow SYNTHETIC banner). No raw data and no key are needed for the main pages.

## Before deploying (after the analysis step)
1. `uv run python scripts/build_results.py` → writes `results/aggregates.json` (aggregates only).
2. `uv run pytest -q` must pass.
3. Commit `results/aggregates.json`, run `./scripts/prepush_check.sh`, push.
4. Check the app locally: `uv run streamlit run app/streamlit_app.py`. The yellow banner must be **gone**.

## Deploy
1. The repo must be **public** before submission (Settings → General → Danger Zone → Change visibility). Run the pre-push check once more first.
2. Go to share.streamlit.io → **Create app** → *Deploy a public app from GitHub*.
   - Repository: `Natpaphonnn/round-number-walls`, branch `main`
   - Main file path: `app/streamlit_app.py`
   - Advanced settings → Python version **3.12**
3. Dependencies come from `requirements.txt` (pinned; no analysis stack). The theme comes from `.streamlit/config.toml`.
4. **Secrets** (Advanced settings → Secrets), only for the two live pages:
   ```toml
   COINGECKO_API_KEY = "…"
   ```
   Paste it there only. Never commit `.streamlit/secrets.toml` (it is gitignored).
   - Without the secret, or after the key expires, "Near a wall" and "Check a token" show a static fallback (pass-through base rates). This is tested in `tests/test_app.py`.
   - Live calls are cached for 5 minutes (`st.cache_data(ttl=300)`) and capped: at most 4 megafilter calls per refresh, and 1 token call plus 1 public Solana RPC call per lookup.
5. Pick a URL such as `one-million-wall.streamlit.app`, then deploy.

## After deploying
- `uv run python scripts/render_readme.py --live-url https://<your-app>.streamlit.app`. It exits non-zero while any `{{RESULT_x}}` placeholder remains, and `tests/test_readme.py` fails too.
- Screenshots: first run `uv run --with playwright playwright install chromium` (one time). Then run `uv run --with playwright python scripts/screenshots.py` to save to `docs/screenshots/`, or add `--url https://<your-app>.streamlit.app` to use the deployed app. It refuses to write README screenshots while the data is synthetic.
- Commit README.md and the screenshots, run the pre-push check, push.
- Check: the app works in a private window; the "Data by CoinGecko API" link is on every page; the prereg tag links open.
