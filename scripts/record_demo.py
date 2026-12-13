"""Record the ≤3-minute demo clip from a local Streamlit run (scenes follow notes/DEMO_SCRIPT.md).
Writes notes/release_assets/ (gitignored): demo_clip_silent.mp4, demo_clip_captions.mp4 (burned-in captions),
voiceover_script.txt (one line per scene, with timestamps).
  uv run --with playwright --with pillow python scripts/record_demo.py --mint <token mint for "Check a token">
The CoinGecko key is passed to the Streamlit child process through its environment only; it is never printed."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rnw import aggregates, config, display  # noqa: E402

OUT = ROOT / "notes" / "release_assets"
W, H = 1280, 800
FONT = "/System/Library/Fonts/Helvetica.ttc"
LEAD_IN, GAP = 1.0, 0.2
SIDE_W, SIDE_Y, MAX_LINES = 290, 270, 6   # caption box over the empty lower sidebar, off every chart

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


def _font():
    from PIL import ImageFont
    return ImageFont.truetype(FONT, 21)


def side_lines(text):
    """Wrap text to the sidebar caption box width."""
    from PIL import Image, ImageDraw
    d, font = ImageDraw.Draw(Image.new("RGBA", (1, 1))), _font()
    lines, cur = [], ""
    for word in text.split():
        if cur and d.textlength(cur + " " + word, font=font) > SIDE_W - 32:
            lines.append(cur); cur = word
        else:
            cur = (cur + " " + word).strip()
    return lines + [cur]


def chunk(line):
    """Split a voice-over line into caption chunks of at most MAX_LINES box lines, breaking at sentence ends."""
    words, chunks, cur = line.split(), [], []
    for word in words:
        if cur and len(side_lines(" ".join(cur + [word]))) > MAX_LINES:
            ends = [j for j, x in enumerate(cur) if x[-1] in ".?!:;,"]
            j = ends[-1] if ends and ends[-1] >= len(cur) // 2 else len(cur) - 1
            chunks.append(cur[:j + 1]); cur = cur[j + 1:]
        cur.append(word)
        if word[-1] in ".?!" and len(side_lines(" ".join(cur))) >= 3:
            chunks.append(cur); cur = []
    return [" ".join(c) for c in chunks + [cur] if c]


def _norm(x):
    return "".join(ch for ch in x.lower() if ch.isalnum())


def word_starts(line, spoken):
    """Clip time at which each script word is spoken: align script words to the transcript's word timings
    (difflib on normalised words), interpolating between matched words."""
    import difflib
    script = [_norm(x) for x in line.split()]
    heard = [_norm(t) for _, _, t in spoken]
    anchors = {}
    for blk in difflib.SequenceMatcher(None, script, heard, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            anchors[blk.a + k] = spoken[blk.b + k][0]
    anchors.setdefault(0, spoken[0][0])
    anchors.setdefault(len(script), spoken[-1][1])
    keys = sorted(anchors)
    out = []
    for i in range(len(script)):
        lo = max(k for k in keys if k <= i); hi = min(k for k in keys if k >= i)
        out.append(anchors[lo] if hi == lo else anchors[lo] + (anchors[hi] - anchors[lo]) * (i - lo) / (hi - lo))
    return out, spoken[-1][1]


def captions(timings=None):
    """Caption chunks for every scene, all in the sidebar box. With timings (per-scene lists of [start, end, word]
    in clip time, from the voice-over transcript) each chunk appears when its first word is spoken; without,
    chunks are timed in proportion to their length."""
    caps = []
    for k, (a, b, _, line) in enumerate(scene_times()):
        chunks = chunk(line)
        if timings:
            starts, last = word_starts(line, timings[k])
            idx = [0]
            for c in chunks[:-1]:
                idx.append(idx[-1] + len(c.split()))
            t0 = [max(starts[i] - 0.15, 0) for i in idx]
            ends = t0[1:] + [last + 1.2]
            caps += [(s, e - GAP, c) for s, e, c in zip(t0, ends, chunks)]
            continue
        a2 = a + LEAD_IN if a > 0 else a          # page changes at scene starts: caption waits for the new page
        total, t = sum(len(c) for c in chunks), a2
        for c in chunks:
            d = (b - a2) * len(c) / total
            caps.append((t, t + d - GAP, c))      # small gap: never two captions at once
            t += d
    caps = [(s, min(e, n[0] - GAP), c) for (s, e, c), n in zip(caps, caps[1:] + [(1e9,)])]  # never two at once
    for (s1, e1, _), (s2, _, _) in zip(caps, caps[1:]):
        assert s1 < e1 < s2, (s1, e1, s2)
    return caps


def caption_png(text, path):
    """Narrow left-aligned box over the empty lower sidebar, so no chart is covered."""
    from PIL import Image, ImageDraw
    font, lines, lh = _font(), side_lines(text), 28
    assert len(lines) <= MAX_LINES, text
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([10, SIDE_Y, 10 + SIDE_W, SIDE_Y + lh * len(lines) + 24], radius=10, fill=(20, 20, 20, 210))
    for i, line in enumerate(lines):
        d.text((26, SIDE_Y + 12 + i * lh), line, font=font, fill=(255, 255, 255, 255))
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

            def to(sel, margin=24, smooth=True):
                """Scroll sel to margin px below the top once it is rendered; retry if a rerun resets the scroll."""
                pg.wait_for_selector(sel, timeout=60_000)
                pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
                for _ in range(3):
                    pg.evaluate("""([s, m, sm]) => { const e = document.querySelector(s);
                        let c = e.parentElement;              // Streamlit scrolls an inner container, not the window
                        while (c && !(c.scrollHeight > c.clientHeight + 1 &&
                                      /(auto|scroll)/.test(getComputedStyle(c).overflowY))) c = c.parentElement;
                        (c || window).scrollBy({top: e.getBoundingClientRect().top - m,
                                                behavior: sm ? 'smooth' : 'instant'}); }""",
                                [sel, margin, smooth])
                    pg.wait_for_timeout(900 if smooth else 300)
                    top_px = pg.evaluate("s => document.querySelector(s).getBoundingClientRect().top", sel)
                    if abs(top_px - margin) < 40:
                        return
                log.append(f"WARN scroll to {sel} landed at {top_px:.0f}px")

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

            def jump(label):
                """Click the picker track at label's position (one rerun); fall back to stepping."""
                track = pg.locator("[data-testid='stSlider'] [role='group'] > div").first
                bb = track.bounding_box()
                i = levels.index(label)
                x = bb["x"] + bb["width"] * i / (len(levels) - 1)
                pg.mouse.click(min(max(x, bb["x"] + 2), bb["x"] + bb["width"] - 2), bb["y"] + bb["height"] / 2)  # stay on the track
                pg.wait_for_timeout(350)
                pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
                if pg.get_by_test_id("stSliderThumbValue").inner_text().strip() != label:
                    pick(label)

            def at(t, what):
                """Wait until clip time t, then log the cue (late cues are reported, not hidden)."""
                until(t)
                log.append(f"{what:34s} cue {t:6.1f}  ran {time.monotonic() - t0:6.1f}")

            log = []
            levels = [display.money(r["T"]) for r in display.levels(aggregates.load()[0])]
            # Before t0 (trimmed off): warm the live list and the token lookup (cached 5 min), then open on home.
            nav("Near a wall (live)"); pg.wait_for_timeout(1500)
            nav("Check a token")
            box = pg.get_by_label("Token mint address")
            box.click(); box.fill(mint); box.press("Enter")
            pg.wait_for_timeout(1500)
            pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
            nav("The $1M Wall"); top()                                     # open at the top: the question, deck, chart
            pg.wait_for_timeout(800)
            # Cue times are clip seconds, set from the voice-over word timings (notes/release_assets/voice):
            # each page change happens in the pause before the paragraph that talks about it.
            t0 = time.monotonic()
            # 1 (0:00) question, deck and hero chart
            # 2 (0:20) hero chart: centre it, sweep the mouse across the bars
            at(20.0, "hero chart")
            chart = pg.locator("[data-testid='stVegaLiteChart']").first
            to("[data-testid='stVegaLiteChart']", 60)
            bb = chart.bounding_box()
            if bb:
                for i in range(56):
                    pg.mouse.move(bb["x"] + bb["width"] * (0.12 + 0.8 * i / 55), bb["y"] + bb["height"] * 0.6)
                    pg.wait_for_timeout(250)
            # 3 (voice 48.7) level picker, levels in the order the voice names them
            at(48.4, "level picker")
            to("[data-testid='stSlider']", 140)
            for t, label in ((51.3, "$500k"), (54.5, "$5M"), (55.6, "$10M"), (58.7, "$722k"), (61.9, "$7.2M"),
                             (65.8, "$1M")):
                at(t, f"pick {label}")
                jump(label)
            # 4 (voice 75.3) live teaser -> live page; (voice 85.8 'check any mint') -> Check a token
            at(72.9, "teaser -> live page")
            to("[data-testid='stButton']", 300, smooth=False)
            pg.get_by_role("button", name="Which tokens are near").click()
            pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
            pg.wait_for_selector("[data-testid='stMain'] h1", timeout=60_000)
            top()
            at(84.6, "check a token")
            nav("Check a token")
            box = pg.get_by_label("Token mint address")
            box.click(); box.type(mint, delay=25); box.press("Enter")
            pg.wait_for_timeout(1500)
            pg.wait_for_selector("[data-testid='stStatusWidget']", state="detached", timeout=60_000)
            # 5 (voice 100.3) what weakens this: home, the three cards, held to 2:00
            at(97.5, "what weakens this")
            top(); nav("The $1M Wall"); to(".cards3", 120)
            at(117.4, "every test")
            # 6 (voice 120.3) every test; tabs follow the voice
            top(); nav("Every test")
            for t, tab in ((123.2, "USD vs SOL"), (124.9, "Pass-through"), (126.3, "Robustness"), (127.6, "USD vs SOL")):
                at(t, f"tab {tab}")
                pg.get_by_role("tab", name=tab).click()
            # 7 (voice 145.3) method
            at(142.5, "method & limits")
            top(); nav("Method & limits"); pg.wait_for_timeout(5000); scroll(900, steps=40, pause=150)
            # 8 (voice 165.3) home: the limits and headline expanders, open the limits, then the footer
            at(160.5, "home expanders")
            top(); nav("The $1M Wall"); to("[data-testid='stExpander']", 260)
            at(166.4, "open limits")
            pg.get_by_text("All 8 limits").click(); pg.wait_for_timeout(1200)
            at(168.8, "footer")
            scroll(1400, steps=20, pause=40)
            until(scene_times()[7][1] + 1.5)                               # spare frames so the cut is a full 175 s
            print("\n".join(log))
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
    ap.add_argument("--timings", type=Path, help="JSON: per-scene [start, end, word] lists in clip time "
                    "(voice-over transcript); times each caption chunk to the voice")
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
    caps = captions(json.loads(a.timings.read_text()) if a.timings else None)
    inputs, chain, last = ["-i", str(silent)], [], "0:v"
    for i, (s, e, text) in enumerate(caps, start=1):
        png = work / f"cap_{i:02d}.png"
        caption_png(text, png)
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
