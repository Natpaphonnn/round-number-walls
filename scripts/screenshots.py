"""Playwright screenshots of the app pages for the README. Starts a local Streamlit server (no key needed;
live pages use their static fallback unless .streamlit/secrets.toml has a key).
  uv run --with playwright python scripts/screenshots.py [--out docs/screenshots] [--synthetic-ok]
First time: uv run --with playwright playwright install chromium
Refuses to write into docs/screenshots while the app would show SYNTHETIC data."""
import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rnw import aggregates  # noqa: E402

SHOTS = [("01_headline.png", "The $1M Wall"), ("02_placebos.png", "Placebo check"),
         ("03_usd_vs_sol.png", "USD vs SOL"), ("04_near_wall.png", "Near a wall (live)"),
         ("05_robustness.png", "Robustness")]

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
ap.add_argument("--url", help="screenshot a deployed app instead of starting one locally")
a = ap.parse_args()
out = Path(a.out).resolve()
_, real = aggregates.load()
if not real and not a.url and out == (ROOT / "docs" / "screenshots").resolve():
    sys.exit("app would show SYNTHETIC data; refusing to write README screenshots (use --out <preview dir>)")
out.mkdir(parents=True, exist_ok=True)

from playwright.sync_api import sync_playwright  # noqa: E402

proc = None
if a.url:
    url = a.url
else:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(ROOT / "app" / "streamlit_app.py"),
                             "--server.port", str(port), "--server.headless", "true"],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close(); break
        except OSError:
            time.sleep(0.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 900}, device_scale_factor=2)
        pg.goto(url, wait_until="networkidle")
        pg.wait_for_selector("text=The $1M Wall", timeout=60_000)
        for fname, label in SHOTS:
            pg.get_by_test_id("stSidebar").get_by_text(label, exact=True).click()
            pg.wait_for_timeout(2500)
            pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
            pg.screenshot(path=str(out / fname), full_page=True)
            print("saved", out / fname)
        b.close()
finally:
    if proc:
        proc.terminate()
