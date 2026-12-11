"""App smoke tests on SYNTHETIC aggregates (no network): every page renders; live pages fall back cleanly
without a key; with a (fake) key the live table renders from patched responses."""
import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402

from rnw import aggregates, display, live  # noqa: E402

from pathlib import Path
APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")
PAGES = ["The $1M Wall", "Near a wall (live)", "Check a token", "Every test", "Method & limits"]


@pytest.fixture(autouse=True)
def no_env_key(monkeypatch):
    monkeypatch.delenv("COINGECKO_API_KEY", raising=False)


def run(page, secrets=None, mint=None):
    at = AppTest.from_file(APP, default_timeout=60)
    if secrets:
        for k, v in secrets.items():
            at.secrets[k] = v
    at.run()
    at.sidebar.radio(key="page").set_value(page).run()
    if mint is not None:
        at.text_input[0].input(mint).run()
    assert not at.exception, at.exception
    return at


def text(at):
    return " ".join(m.value for m in at.markdown) + " " + " ".join(c.value for c in at.caption)


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders(page):
    at = run(page)
    t = text(at)
    assert "CoinGecko API" in t                     # attribution on every page
    assert not at.info and not display.banned_words(t)   # no st.info boxes; no banned words
    _, is_real = aggregates.load()
    if is_real:                                     # committed final results: no synthetic banner anywhere
        assert "SYNTHETIC" not in t
    elif page not in ("Method & limits",):
        assert "SYNTHETIC" in t or page in ("Near a wall (live)", "Check a token")


def test_home_shows_headline_number_and_endpoint():
    at = run("The $1M Wall")
    t = text(at)
    assert "Normalised bump ratio" in t and "Endpoint:" in t and "prereg-v1" in t


def test_every_test_page_has_four_tabs():
    at = run("Every test")
    assert [t.label for t in at.tabs] == ["Other levels", "USD vs SOL", "Pass-through", "Robustness"]


def test_level_picker_readout():
    R, _ = aggregates.load()
    at = run("The $1M Wall")
    levels = display.levels(R)
    assert at.select_slider(key="level_pick").options == [display.money(r["T"]) for r in levels]
    for r in (levels[0], levels[-1]):
        at.select_slider(key="level_pick").set_value(r["T"]).run()
        assert not at.exception
        t = text(at)
        assert f"{display.bump_word(r)}</b> at {display.money(r['T'])}" in t and f"{r['W']:.2f}×" in t
        assert "just under than the trend" not in t        # clause shown for $1M only
    assert R["primary"]["T"] not in (levels[0]["T"], levels[-1]["T"])
    at.select_slider(key="level_pick").set_value(R["primary"]["T"]).run()
    assert f"about {R['primary']['b']:.0f} more just under than the trend predicts." in text(at)


def test_live_teaser_navigates():
    at = run("The $1M Wall")
    at.button[0].click().run()
    assert at.sidebar.radio(key="page").value == "Near a wall (live)" and "Live list is off right now" in text(at)


def test_live_page_falls_back_without_key():
    at = run("Near a wall (live)")
    t = text(at)
    pt = aggregates.load()[0]["primary"]["pass_through"]
    assert "Live list is off right now" in t and f"{pt['rate']:.1%}" in t and "Endpoint when on:" in t
    assert "where any token goes next" in t and "where this token goes next" not in t
    assert "not a forecast, not advice" in t


def test_check_token_falls_back_without_key():
    at = run("Check a token", mint="So11111111111111111111111111111111111111112")
    assert "Live lookup is off right now" in text(at) and "where this token goes next" in text(at)


def test_live_page_with_key_uses_live_rows(monkeypatch):
    monkeypatch.setattr(live, "near_wall", lambda key: [
        {"wall": "$1M", "token": "TEST", "pool": "P", "fdv_usd": 950_000.0, "gap_to_wall_pct": 5.3, "vol_24h_usd": 1e5}])
    at = run("Near a wall (live)", secrets={"COINGECKO_API_KEY": "test-not-a-real-key"})
    assert len(at.dataframe) == 1 and "Live list is off right now" not in text(at)
    assert "where any token goes next" in text(at)


def test_get_key_fallbacks():
    assert live.get_key(None, {}) is None
    assert live.get_key({"COINGECKO_API_KEY": "  "}, {}) is None
    assert live.get_key({}, {"COINGECKO_API_KEY": "k"}) == "k"

    class Broken:
        def __contains__(self, k):
            raise FileNotFoundError("no secrets.toml")
    assert live.get_key(Broken(), {}) is None
    assert live.near_wall(None) is None and live.check_token(None, "x" * 40) is None
    assert live.check_token("k", "not a mint!") is None


def test_app_modules_import_without_analysis_stack():
    """The deployed app needs only requirements.txt (no statsmodels/pyarrow)."""
    import subprocess, sys
    code = ("import sys; sys.modules['statsmodels']=None; sys.modules['pyarrow']=None; sys.path.insert(0,'src'); "
            "import rnw.aggregates, rnw.live, rnw.headline; r,_=rnw.aggregates.load(); assert 'primary' in r")
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert subprocess.run([sys.executable, "-c", code], cwd=root).returncode == 0


def test_live_daily_cap(monkeypatch):
    from datetime import datetime, timezone
    monkeypatch.setattr(live, "_usage", {"day": None, "n": 0})
    d1 = datetime(2026, 12, 15, 10, tzinfo=timezone.utc)
    assert all(live._take(1, d1) for _ in range(live.DAILY_CAP))
    assert live._take(1, d1) is False                       # cap reached
    assert live._take(1, datetime(2026, 12, 16, 0, 1, tzinfo=timezone.utc))   # resets next UTC day

    calls = []
    monkeypatch.setattr(live.requests, "get", lambda *a, **k: calls.append(1))
    monkeypatch.setattr(live, "_usage", {"day": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "n": live.DAILY_CAP})
    assert live.near_wall("k") is None and calls == []      # no request once capped -> static fallback
