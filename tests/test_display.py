"""Display layer after the results (FABLE results review Q4): verdict-led home page, verbatim §7 box, Limits,
no generated 'neither' strings shown as the finding, no banned words."""
import json
from pathlib import Path

import pytest

from rnw import display

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "results" / "aggregates.json"
pytestmark = pytest.mark.skipif(not REAL.exists(), reason="no final results yet")
BOX = ("Pre-registered attribution headline (§7, 'neither'): 'The $1M wall is a myth.' The excess was not confirmed "
       "where $1M and 10,000 SOL are far apart (1.08×, 0.93–1.25, 322 tokens per side: too few to tell), and there is "
       "none at 10,000 SOL (1.04×, 0.95–1.14).")


@pytest.fixture(scope="module")
def R():
    return json.loads(REAL.read_text())


def test_box_is_verbatim(R):
    assert display.attribution_box(R) == BOX


def test_chart_title_is_the_verdict_one(R):
    assert display.chart_title(R) == "A small wall: 1.19× more peaks just below $1M"


def test_limits_cover_q3_items(R):
    L = " ".join(display.limits(R))
    for s in ("hourly highs (1.06×, 0.97–1.15)", "hourly closes (0.89×, 0.75–1.04)", "1.28× (1.04–1.65) from 132",
              "4 of 13 counted placebos", "$722k 1.12", "$1.32M 0.83", "$1.38M 0.85", "$7.20M 1.26", "#1 of 14",
              "about 205 tokens", "about 16", "99,998 of 100,020", "22 daily-data errors", "0.4%", "max 2.0B",
              "14,740 SOL fee test and 3 of the 16 placebos", "applied per run", "1.4%", "1.13× (1.03–1.24)"):
        assert s in L, s
    assert not display.banned_words(L)


def test_readme_top_and_no_generated_strings():
    t = (ROOT / "README.md").read_text()
    top = t[: t.index("## What we found")]
    assert "Verdict: Weak wall" in top and BOX in top and "**Limits**" in top
    assert "We fixed the test in advance, then screened 99,998 pump.fun graduates from Aug–Oct 2026 with CoinGecko daily candles; the 32,918 that traded above $250k were priced to the minute." in top
    assert "vanish" not in t and "not about the number" not in t and "Wall Is a Myth" not in t
    assert not display.banned_words(t.replace("wall is real", ""))     # prereg §7 row names are not in README


def test_home_page_order(R):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60).run()
    assert not at.exception
    md = " ".join(m.value for m in at.markdown)
    assert at.title[0].value == display.H1 == "Do pump.fun tokens top out just under $1M?"
    deck = display.deck(R)
    assert deck.startswith("A little. About 205 more tokens peaked just under $1M than the trend predicts.")
    order = [display.kicker(R), deck, "Pre-registered verdict: Weak wall", "≈205</div>", "#1 of 14",
             "Normalised bump ratio", "Try another price", "What weakens this", "Which tokens are near"]
    order[6] = display.other_levels_sentence(R)
    idx = [md.index(x) if x in md else -1 for x in order[:6]] + [md.index(order[6])]
    assert -1 not in idx and idx == sorted(idx), idx
    assert display.kicker(R) == "100,000 SOLANA TOKENS · ONE TEST, FIXED IN ADVANCE"
    assert "1.19×" in md and "1.08–1.31" in md
    assert "$722k" in md and "$7.2M" in md and "$5M and $10M show none" in md
    labels = [e.label for e in at.expander]
    assert labels == ["All 8 limits", "Pre-registered headline, verbatim"]
    assert BOX in [m.value for m in at.expander[1].markdown]
    lim = at.expander[0].markdown[0].value
    assert all(x in lim for x in display.limits(R)) and len(display.limits(R)) == 8
    assert not at.info
    assert [b.label for b in at.button] == ["Which tokens are near $1M right now? →"]
    assert "only round numbers" not in md
    assert "vanish" not in md and "not about the number" not in md and "Is a Myth" not in md
    assert not display.banned_words(md + " ".join(lim) + BOX)
