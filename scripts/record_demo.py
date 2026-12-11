"""Record the ≤3-minute demo clip from a local Streamlit run (scenes follow notes/DEMO_SCRIPT.md).
Writes notes/release_assets/ (gitignored): demo_clip_silent.mp4, demo_clip_captions.mp4 (burned-in captions),
voiceover_script.txt (one line per scene, with timestamps).
  uv run --with playwright --with pillow python scripts/record_demo.py --mint <token mint for "Check a token">
The CoinGecko key is passed to the Streamlit child process through its environment only; it is never printed."""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rnw import aggregates, config, display  # noqa: E402

OUT = ROOT / "notes" / "release_assets"
W, H = 1280, 800
FONT = "/System/Library/Fonts/Helvetica.ttc"
LEAD_IN, GAP = 1.0, 0.2
SIDE_SCENES, SIDE_W, SIDE_Y = 2, 290, 270   # hero-chart scenes: caption in the empty lower sidebar, off the chart

# (seconds, screen, voiceover line). Reviewed numbers only (FABLE results review Q2/Q3).
SCENES = [
    (20, "Home: question, deck and hero chart",
     "Do pump.fun tokens top out just under a million dollars? I tested it on 100,000 Solana tokens that graduated "
     "from pump.fun from August to October 2026, with one test fixed in advance. The answer: a little."),
    (25, "Hero chart: bars, trend line, orange excess",
     "Grey bars show where each token's all-time high landed. The line is the trend fitted without the bands around "
     "$1M. The orange is the pile-up: about 205 more tokens peaked just under $1M than the trend predicts, 1.19 times, "
     "with a 95% interval of 1.08 to 1.31. But 94.3% of tokens that reached $905k still went past $1M; 95.1% were "
     "expected to."),
    (30, "Try another price: level picker",
     "Is $1M special? Pick another price. $500k shows a similar bump, 1.19. $5M and $10M show none. Ordinary levels "
     "bump too: $722k at 1.12 and $7.2M at 1.26, and two levels dip. $1M still ranks first of 14 on strength of "
     "evidence, so the pre-registered verdict is a weak wall."),
    (25, "Near a wall (live), then Check a token",
     "This page lists tokens that are right now within 10% below a wall, from the CoinGecko API, next to the cohort "
     "base rate. A base rate, not a forecast, not advice. You can also check any mint."),
    (20, "What weakens this",
     "What weakens this: the bump shows only with the minute-level peak, not with hourly highs or hourly closes. At "
     "10,000 SOL there is no bump, 1.04. And 205 tokens is 0.6% of the cohort."),
    (25, "Every test: other levels, USD vs SOL",
     "Every test is on one page: placebo levels, USD against SOL, pass-through rates and every robustness run. The "
     "subsample meant to separate $1M from 10,000 SOL was too small to tell, so the pre-registered attribution "
     "headline reads 'The $1M wall is a myth'."),
    (20, "Method & limits",
     "Every rule was git-tagged before any peak was opened, and every deviation is listed. The cohort comes from "
     "Solana RPC; prices come from CoinGecko's on-chain OHLCV, down to the minute."),
    (10, "Home: limits, headline and footer",
     "All eight limits and the pre-registered headline are one click away. Data by CoinGecko API."),
]


def ts(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


def scene_times():
    t, out = 0, []
    for d, screen, line in SCENES:
        out.append((t, t + d, screen, line))
        t += d
    return out


def captions():
    """Split each scene's line into ≤ 2-line chunks, timed in proportion to their length."""
    caps = []
    for k, (a, b, _, line) in enumerate(scene_times()):
        chunks = textwrap.wrap(line, 84, break_long_words=False)
        chunks = [" ".join(chunks[i:i + 2]) for i in range(0, len(chunks), 2)]
        a2 = a + LEAD_IN if a > 0 else a          # page changes at scene starts: caption waits for the new page
        total, t = sum(len(c) for c in chunks), a2
        for c in chunks:
            d = (b - a2) * len(c) / total
            caps.append((t, t + d - GAP, c, k < SIDE_SCENES))      # small gap: never two captions at once
            t += d
    return caps


def caption_png(text, path, side=False):
    from PIL import Image, ImageDraw, ImageFont
    if side:                                    # narrow left-aligned box over the empty lower sidebar
        font = ImageFont.truetype(FONT, 21)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        lines, cur = [], ""
        for word in text.split():
            if cur and d.textlength(cur + " " + word, font=font) > SIDE_W - 32:
                lines.append(cur); cur = word
            else:
                cur = (cur + " " + word).strip()
        lines.append(cur)
        lh = 28
        d.rounded_rectangle([10, SIDE_Y, 10 + SIDE_W, SIDE_Y + lh * len(lines) + 24], radius=10, fill=(20, 20, 20, 210))
        for i, line in enumerate(lines):
            d.text((26, SIDE_Y + 12 + i * lh), line, font=font, fill=(255, 255, 255, 255))
        img.save(path)
        return
    font = ImageFont.truetype(FONT, 26)
    lines = textwrap.wrap(text, 84, break_long_words=False)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lh = 36
    box_h = lh * len(lines) + 28
    y0 = H - box_h - 28
    widths = [d.textlength(line, font=font) for line in lines]
    bw = max(widths) + 48
    d.rounded_rectangle([(W - bw) / 2, y0, (W + bw) / 2, y0 + box_h], radius=10, fill=(20, 20, 20, 200))
    for i, (line, w) in enumerate(zip(lines, widths)):
        d.text(((W - w) / 2, y0 + 14 + i * lh), line, font=font, fill=(255, 255, 255, 255))
    img.save(path)


def record(mint: str, raw_dir: Path) -> tuple[Path, float]:
    from playwright.sync_api import sync_playwright
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(os.environ)
    key = config.coingecko_key()
    if key:
        env["COINGECKO_API_KEY"] = key          # child process only; never printed
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(ROOT / "app" / "streamlit_app.py"),
                             "--server.port", str(port), "--server.headless", "true"],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            break
        except OSError:
            time.sleep(0.5)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(raw_dir),
                                record_video_size={"width": W, "height": H})
            pg = ctx.new_page()
            t_video = time.monotonic()
            pg.goto(url, wait_until="networkidle")
            pg.wait_for_selector("[data-testid='stVegaLiteChart']", timeout=60_000)
            pg.wait_for_timeout(2500)                                   # web fonts and chart drawn
            pg.evaluate("""() => { const e = document.querySelector('.deck');
                window.scrollBy(0, e.getBoundingClientRect().top - 24); }""")   # open on the deck + hero chart
            pg.wait_for_timeout(800)

            def nav(label):
                pg.get_by_test_id("stSidebar").get_by_text(label, exact=True).click()
                pg.wait_for_timeout(800)
                pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
                pg.wait_for_selector("[data-testid='stMain'] h1, [data-testid='stMain'] h2", timeout=60_000)
                pg.wait_for_timeout(1200)          # let the new page settle: no blank or half-drawn frame

            def scroll(total, steps=20, pause=60):
                pg.mouse.move(W * 0.6, H * 0.5)
                for _ in range(steps):
                    pg.mouse.wheel(0, total / steps)
                    pg.wait_for_timeout(pause)

            def until(t_end):
                left = t_end - (time.monotonic() - t0)
                if left > 0:
                    pg.wait_for_timeout(int(left * 1000))

            def top():
                pg.mouse.move(W * 0.6, H * 0.5)
                pg.mouse.wheel(0, -20000)
                pg.wait_for_timeout(300)

            def to(sel, margin=24):
                pg.evaluate("""([s, m]) => { const e = document.querySelector(s);
                    window.scrollBy({top: e.getBoundingClientRect().top - m, behavior: 'smooth'}); }""", [sel, margin])
                pg.wait_for_timeout(900)

            def pick(label):
                """Step the level picker one option at a time (each step reruns the app) until it shows label."""
                val = pg.get_by_test_id("stSliderThumbValue")
                options = [o for o in levels]
                for _ in range(len(options)):
                    cur = val.inner_text().strip()
                    if cur == label:
                        return
                    key = "ArrowRight" if options.index(label) > options.index(cur) else "ArrowLeft"
                    pg.locator("[data-testid='stSlider'] input").first.press(key)   # react-aria hidden range input
                    pg.wait_for_timeout(350)
                    pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
                    pg.wait_for_timeout(150)

            levels = [display.money(r["T"]) for r in display.levels(aggregates.load()[0])]
            T = scene_times()
            t0 = time.monotonic()
            # 1 opens on the deck and hero chart (scrolled there before t0)
            until(T[0][1])
            # 2 hero chart: centre it, sweep the mouse across the bars
            chart = pg.locator("[data-testid='stVegaLiteChart']").first
            to("[data-testid='stVegaLiteChart']", 60)
            bb = chart.bounding_box()
            if bb:
                for i in range(60):
                    pg.mouse.move(bb["x"] + bb["width"] * (0.12 + 0.8 * i / 59), bb["y"] + bb["height"] * 0.6)
                    pg.wait_for_timeout(250)
            until(T[1][1])
            # 3 level picker: $1M -> $500k -> $722k -> $5M -> $7.2M -> back to $1M
            to("[data-testid='stSlider']", 140)
            for label in ("$500k", "$722k", "$5M", "$7.2M", "$1M"):
                pick(label); pg.wait_for_timeout(3000)
            until(T[2][1])
            # 4 live teaser -> live page, then check a token
            pg.get_by_role("button", name="Which tokens are near").scroll_into_view_if_needed()
            pg.wait_for_timeout(1200)
            pg.get_by_role("button", name="Which tokens are near").click()
            pg.wait_for_timeout(800)
            pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
            top(); pg.wait_for_timeout(9000)
            nav("Check a token")
            box = pg.get_by_label("Token mint address")
            box.click(); box.type(mint, delay=25); box.press("Enter")
            pg.wait_for_timeout(1500)
            pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
            until(T[3][1])
            # 5 what weakens this
            top(); nav("The $1M Wall"); to(".cards3", 120)
            until(T[4][1])
            # 6 every test: other levels, then USD vs SOL
            top(); nav("Every test"); pg.wait_for_timeout(6000); scroll(450, steps=25, pause=100)
            pg.wait_for_timeout(3000); top()
            pg.get_by_role("tab", name="USD vs SOL").click(); pg.wait_for_timeout(1500)
            until(T[5][1])
            # 7 method
            top(); nav("Method & limits"); pg.wait_for_timeout(5000); scroll(900, steps=40, pause=150)
            until(T[6][1])
            # 8 home: open the limits expander, show the footer
            top(); nav("The $1M Wall"); to("[data-testid='stExpander']", 200)
            pg.get_by_text("All 8 limits").click(); pg.wait_for_timeout(1500)
            scroll(700, steps=20, pause=60)
            until(T[7][1])
            offset = t0 - t_video
            video = Path(pg.video.path())
            ctx.close()
            b.close()
        return video, offset
    finally:
        proc.terminate()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mint")
    ap.add_argument("--captions-only", action="store_true", help="reuse demo_clip_silent.mp4; redo captions")
    a = ap.parse_args()
    if not a.captions_only and not a.mint:
        sys.exit("--mint is required unless --captions-only")
    _, real = aggregates.load()
    if not real:
        sys.exit("app would show SYNTHETIC data; refusing to record")
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / "_work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    total = sum(d for d, _, _ in SCENES)
    assert total <= 180, total
    silent = OUT / "demo_clip_silent.mp4"
    if not a.captions_only:
        video, offset = record(a.mint, work)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{offset:.2f}", "-i", str(video), "-t", str(total),
                        "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-an", str(silent)],
                       check=True)
    caps = captions()
    inputs, chain, last = ["-i", str(silent)], [], "0:v"
    for i, (s, e, text, side) in enumerate(caps, start=1):
        png = work / f"cap_{i:02d}.png"
        caption_png(text, png, side)
        inputs += ["-i", str(png)]
        chain.append(f"[{last}][{i}:v]overlay=0:0:enable='between(t,{s:.2f},{e:.2f})'[v{i}]")
        last = f"v{i}"
    script = work / "filters.txt"
    script.write_text(";\n".join(chain))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-/filter_complex", str(script),
                    "-map", f"[{last}]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                    str(OUT / "demo_clip_captions.mp4")], check=True)
    vo = [f"[{ts(s)}–{ts(e)}] ({screen}) {line}" for s, e, screen, line in scene_times()]
    (OUT / "voiceover_script.txt").write_text("\n".join(vo) + "\n")
    shutil.rmtree(work, ignore_errors=True)
    print("wrote", silent, OUT / "demo_clip_captions.mp4", OUT / "voiceover_script.txt")


if __name__ == "__main__":
    main()
