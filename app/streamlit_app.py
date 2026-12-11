"""The $1M Wall — Streamlit app. Main pages read committed aggregates only (results/aggregates.json, or the
SYNTHETIC demo file before final results exist). Every number on screen is read from the aggregates at runtime.
Live pages use a CoinGecko key from st.secrets and fall back to static results if it is missing or expired."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import altair as alt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import importlib  # noqa: E402

from rnw import display, aggregates, live  # noqa: E402

# Streamlit Cloud keeps imported modules across a git-pull redeploy; display is stateless, so reload it to pick up
# new helpers (live is not reloaded: it holds the daily call counter).
display = importlib.reload(display)
money = display.money

ACCENT = "#C2410C"
INK = "#1C1917"
MUTED = "#57534E"
GREY = "#A8A29E"
HAIR = "#E7E5E4"
PAPER = "#FBFAF7"
REPO = "https://github.com/Natpaphonnn/round-number-walls"
PAGES = ["The $1M Wall", "Near a wall (live)", "Check a token", "Every test", "Method & limits"]
BASE_RATE_CAVEAT = "This describes past all-time highs. It says nothing about where this token goes next."
LIVE_CAVEAT = "This describes past all-time highs. It says nothing about where any token goes next."

st.set_page_config(page_title="The $1M Wall", page_icon="🧱", layout="centered")
st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Inter:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap');
html, body, .stApp, .stMarkdown, p, li, label {{font-family:'Source Serif 4', Georgia, serif; color:{INK}}}
.stApp {{background:{PAPER}}}
h1, h2, h3, h4 {{font-family:'Fraunces', Georgia, serif !important; letter-spacing:-0.01em; color:{INK}}}
h1 {{font-weight:700 !important; line-height:1.1 !important}}
.block-container {{max-width:720px; padding-top:2.2rem}}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stHeaderActionElements"], footer, #MainMenu {{display:none !important}}
header[data-testid="stHeader"] {{background:transparent}}
[data-testid="stSidebar"] {{background:#F5F3EE; border-right:1px solid {HAIR}}}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] a {{font-family:'Inter', sans-serif}}
.kicker {{font-family:'Inter', sans-serif; text-transform:uppercase; letter-spacing:.09em; font-size:.74rem; color:{MUTED}; font-weight:600; margin-bottom:.2rem}}
.deck {{font-size:1.22rem; line-height:1.5; margin:.2rem 0 .9rem 0}}
.pill {{display:inline-block; font-family:'Inter', sans-serif; font-size:.8rem; font-weight:600; color:{ACCENT}; border:1px solid {ACCENT}; border-radius:999px; padding:.14rem .7rem; margin-bottom:1rem}}
.tiles {{display:grid; grid-template-columns:repeat(3, 1fr); gap:.7rem; margin:.2rem 0 1.2rem 0}}
.tile, .card {{border:1px solid {HAIR}; border-radius:4px; padding:.8rem .9rem; background:#FFFFFF}}
.tile .n {{font-family:'Fraunces', Georgia, serif; font-size:1.85rem; font-weight:700; line-height:1.1}}
.tile .n.a {{color:{ACCENT}}}
.tile .l, .card .t {{font-family:'Inter', sans-serif; font-size:.8rem; color:{MUTED}; line-height:1.35; margin-top:.25rem}}
.card {{margin:.45rem 0}}
.card h4 {{font-family:'Inter', sans-serif !important; font-size:.9rem; font-weight:600; margin:0 0 .3rem 0; padding:0}}
.card p {{margin:0; font-size:.92rem; line-height:1.45}}
.cards3 {{display:grid; grid-template-columns:repeat(3, 1fr); gap:.7rem}}
.readout {{border-left:3px solid {ACCENT}; padding:.2rem 0 .2rem .8rem; margin:.4rem 0 .6rem 0}}
.readout b.w {{font-family:'Inter', sans-serif; font-size:.78rem; letter-spacing:.06em; text-transform:uppercase; color:{ACCENT}}}
.cap, .endpoint {{font-family:'Inter', sans-serif; font-size:.78rem; color:{MUTED}; line-height:1.45}}
.strip {{font-family:'Inter', sans-serif; font-size:.76rem; color:{MUTED}; border-top:1px solid {HAIR}; padding-top:.6rem; margin-top:1.6rem}}
.strip a, .endpoint a {{color:{MUTED}}}
.synth {{background:#FEF3C7; border:1px solid #F59E0B; padding:.4rem .7rem; border-radius:4px; font-size:.85rem}}
[data-testid="stExpander"] details {{border:1px solid {HAIR}; border-radius:4px; background:#FFFFFF}}
[data-testid="stExpander"] summary p {{font-family:'Inter', sans-serif; font-weight:600; font-size:.9rem}}
.stButton button {{width:100%; text-align:left; justify-content:flex-start; border:1px solid {HAIR}; border-radius:4px; background:#FFFFFF; font-family:'Inter', sans-serif; font-weight:600; color:{INK}; padding:.9rem 1rem}}
.stButton button:hover {{border-color:{ACCENT}; color:{ACCENT}}}
@media (max-width: 640px) {{ .tiles, .cards3 {{grid-template-columns:1fr}} }}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load_results():
    return aggregates.load()


R, IS_REAL = load_results()
P = R["primary"]
LEAD = R["pooled"] if R.get("lead") == "pooled" and R.get("pooled") else P
T1 = P["T"]
S10 = R["sol"]["secondary_10k"]


def card(title, body, extra=""):
    st.markdown(f'<div class="card"><h4>{title}</h4><p>{body}</p>{extra}</div>', unsafe_allow_html=True)


def endpoint(key):
    st.markdown(f'<div class="endpoint">Endpoint: {R["endpoints"][key]}</div>', unsafe_allow_html=True)


def synth_banner():
    if not IS_REAL:
        st.markdown('<div class="synth"><b>SYNTHETIC DEMO DATA.</b> Final results are not in yet; every number '
                    'on this page is from simulated tokens used to build and test the app.</div>', unsafe_allow_html=True)


def bottom_strip():
    c, tags = R["cohort"], R.get("prereg_tags", {})
    tag_txt = " · ".join(f'<a href="{REPO}/tree/{t}">{t}</a> <code>{h}</code>' for t, h in tags.items() if h)
    st.markdown(f'<div class="strip">n = {c.get("n_eligible", 0):,} tokens · cohort: pump.fun→PumpSwap graduates, '
                f'{c.get("start", "?")} – {c.get("end", "?")} · snapshot {c.get("snapshot_utc", "?")} · '
                f'pre-registered: {tag_txt} · Data by <a href="https://www.coingecko.com/en/api">CoinGecko API</a> · '
                f'Not financial advice.</div>', unsafe_allow_html=True)


def go(page):
    st.session_state["page"] = page


def show(chart):
    """House chart style: no gridlines, no view stroke, no legends (direct labels instead)."""
    ch = (chart.configure(background=PAPER)          # configure() replaces the whole config, so it goes first
          .configure_view(strokeWidth=0)
          .configure_axis(grid=False, labelFont="Inter", titleFont="Inter", labelColor=MUTED, titleColor=MUTED,
                          titleFontWeight=500, titlePadding=10, labelFontSize=11, titleFontSize=11, domainColor="#D6D3D1",
                          tickColor="#D6D3D1")
          .configure_title(font="Fraunces", fontSize=19, fontWeight=600, anchor="start", color=INK, offset=12)
          .configure_text(font="Inter")
          .configure_legend(disable=True))
    st.altair_chart(ch, theme=None, width="stretch")


# ---------------- charts ----------------
def chart1(rule_T=None):
    c1, curve = R["chart1"], P["curve"]
    e = np.array(c1["edges_usd"])
    rule_T = rule_T if rule_T and e[0] <= rule_T <= e[-1] else T1
    bars = pd.DataFrame({"lo": e[:-1], "hi": e[1:], "obs": c1["obs"]})
    ce = np.exp(np.array(curve["edges"]))
    cf = pd.DataFrame({"lo": ce[:-1], "hi": ce[1:], "cf": curve["cf"], "cf_lo": curve["cf_lo"],
                       "cf_hi": curve["cf_hi"], "own": curve["own"], "obs": curve["obs"]})
    cf["mid"] = np.sqrt(cf.lo * cf.hi)
    exc = cf[cf.own & (cf.hi <= T1 * 1.0001) & (cf.obs > cf.cf)]
    ymax = float(max(c1["obs"]))
    x = alt.X("lo:Q", scale=alt.Scale(type="log", domain=[float(e[0]), float(e[-1])], nice=False),
              axis=alt.Axis(title="Highest market cap each token ever reached (log scale)", format="$~s",
                            values=[3e5, 5e5, T1, 2e6, 3e6]))
    base_bars = alt.Chart(bars).mark_rect(color="#D6D3D1").encode(
        x=x, x2="hi:Q", y=alt.Y("obs:Q", title="Tokens per 5% band", axis=alt.Axis(tickCount=4)), y2=alt.datum(0),
        tooltip=[alt.Tooltip("lo:Q", format="$,.0f", title="from"), alt.Tooltip("hi:Q", format="$,.0f", title="to"),
                 alt.Tooltip("obs:Q", title="tokens")])
    excess = alt.Chart(exc).mark_rect(color=ACCENT).encode(x="lo:Q", x2="hi:Q", y="obs:Q", y2="cf:Q")
    band = alt.Chart(cf).mark_area(color=INK, opacity=0.10).encode(x="mid:Q", y="cf_lo:Q", y2="cf_hi:Q")
    line = alt.Chart(cf).mark_line(color=INK, strokeWidth=2).encode(x="mid:Q", y="cf:Q")
    end = cf.iloc[[-4]]
    trend_lbl = alt.Chart(end.assign(t="trend without $1M")).mark_text(
        align="left", dx=6, dy=-12, fontSize=11, color=INK, fontStyle="italic").encode(x="mid:Q", y="cf:Q", text="t:N")
    callout = alt.Chart(pd.DataFrame({"x": [T1 * 1.06], "y": [ymax * 0.80],
                                      "t": [f"≈{P['b']:.0f} more tokens peaked here\nthan the trend predicts"]})).mark_text(
        align="left", baseline="top", lineBreak="\n", fontSize=12, fontWeight=600, color=ACCENT).encode(
        x="x:Q", y="y:Q", text="t:N")
    rule_col = ACCENT if abs(rule_T - T1) < 1 else INK
    rule = alt.Chart(pd.DataFrame({"x": [rule_T]})).mark_rule(color=rule_col, strokeDash=[4, 3], strokeWidth=1.5).encode(x="x:Q")
    rule_lbl = alt.Chart(pd.DataFrame({"x": [rule_T], "y": [ymax * 1.08], "t": [money(rule_T)]})).mark_text(
        align="left", dx=4, fontSize=11, fontWeight=600, color=rule_col).encode(x="x:Q", y="y:Q", text="t:N")
    return (base_bars + band + line + excess + rule + rule_lbl + trend_lbl + callout).properties(
        title=f"A small pile-up just under {money(T1)}", height=330)


def levels_chart(sel_T):
    rows = display.levels(R)
    df = pd.DataFrame([{"level": r["T"], "W": r["W"], "lo": r["ci"][0], "hi": r["ci"][1], "kind": r["kind"],
                        "name": money(r["T"])} for r in rows])
    x = alt.X("level:Q", scale=alt.Scale(type="log", nice=False, domain=[df.level.min() * 0.85, df.level.max() * 1.15]),
              axis=alt.Axis(format="$~s", title="Price level (log scale)",
                                                                     values=[5e5, T1, 2e6, 5e6, 1e7]))
    col = alt.Color("kind:N", scale=alt.Scale(domain=["$1M", "round", "placebo"], range=[ACCENT, INK, GREY]))
    one = alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 3]).encode(y="y:Q")
    one_lbl = alt.Chart(pd.DataFrame({"x": [df.level.min() * 0.85], "y": [1.0], "t": ["1.00× = no bump"]})).mark_text(
        align="left", dx=2, dy=-7, fontSize=10, color=MUTED).encode(x="x:Q", y="y:Q", text="t:N")
    err = alt.Chart(df).mark_rule(strokeWidth=1.2).encode(
        x=x, y=alt.Y("lo:Q", title="Bump size (×, 95% CI)", scale=alt.Scale(zero=False)), y2="hi:Q", color=col)
    pts = alt.Chart(df).mark_circle(size=55, opacity=1).encode(x="level:Q", y="W:Q", color=col,
                                                               tooltip=["name", "W", "lo", "hi"])
    sel = alt.Chart(df[np.isclose(df.level, sel_T)]).mark_point(size=260, strokeWidth=2, color=INK).encode(
        x="level:Q", y="W:Q")
    lbl = alt.Chart(df[np.isclose(df.level, sel_T) | (df.kind == "$1M")]).mark_text(
        align="left", dx=9, dy=-9, fontSize=11, fontWeight=600).encode(x="level:Q", y="hi:Q", text="name:N", color=col)
    return (one + one_lbl + err + pts + sel + lbl).properties(height=230)


def placebo_chart():
    rows = [r for r in R["placebos"] if "W" in r]
    df = pd.DataFrame([{"level": r["T"], "W": r["W"], "lo": r["ci"][0], "hi": r["ci"][1], "z": r["z"],
                        "kind": "placebo" if r.get("counted") else "not ranked"} for r in rows]
                      + [{"level": T1, "W": P["W"], "lo": P["ci"][0], "hi": P["ci"][1], "z": P["z"], "kind": "$1M"}])
    x = alt.X("level:Q", scale=alt.Scale(type="log", nice=False, domain=[df.level.min() * 0.9, df.level.max() * 1.1]),
              axis=alt.Axis(format="$~s", title="Level (log scale)"))
    color = alt.Color("kind:N", scale=alt.Scale(domain=["$1M", "placebo", "not ranked"], range=[ACCENT, INK, GREY]))
    err = alt.Chart(df).mark_rule().encode(x=x, y=alt.Y("lo:Q", title="W (95% CI)", scale=alt.Scale(zero=False)),
                                           y2="hi:Q", color=color)
    pts = alt.Chart(df).mark_circle(size=60, opacity=1).encode(x="level:Q", y="W:Q", color=color,
                                                                tooltip=["level", "W", "lo", "hi", "z"])
    lbl = alt.Chart(df[df.kind == "$1M"].assign(t=money(T1))).mark_text(align="left", dx=8, fontWeight=600,
                                                                         color=ACCENT).encode(x="level:Q", y="W:Q", text="t:N")
    one = alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 2]).encode(y="y:Q")
    return (one + err + pts + lbl).properties(height=280, title=(
        f"{money(T1)} ranks #{P['z_rank']} of {P['n_placebos_counted'] + 1} on z = ln W / SE"))


def forest_chart():
    rows = [{"level": money(T1), "W": P["W"], "lo": P["ci"][0], "hi": P["ci"][1]}] + \
           [{"level": money(f["T"]), "W": f["W"], "lo": f["ci"][0], "hi": f["ci"][1]} for f in R["family"] if "W" in f] + \
           [{"level": "pooled", "W": LEAD["W"], "lo": LEAD["ci"][0], "hi": LEAD["ci"][1]}]
    df = pd.DataFrame(rows)
    y = alt.Y("level:N", sort=None, title=None)
    col = alt.condition(alt.datum.level == "pooled", alt.value(ACCENT), alt.value(INK))
    return (alt.Chart(df).mark_rule().encode(y=y, x=alt.X("lo:Q", title="W (95% CI)"), x2="hi:Q", color=col)
            + alt.Chart(df).mark_circle(size=70, opacity=1).encode(y=y, x="W:Q", color=col)
            + alt.Chart(pd.DataFrame({"x": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 2]).encode(x="x:Q")
            ).properties(height=30 * len(df))


def scan_chart():
    pts = [p for p in R["level_scan"]["points"] if "W" in p]
    df = pd.DataFrame([{"level": p["T"], "W": p["W"], "lo": p["ci"][0], "hi": p["ci"][1], "name": money(p["T"]),
                        "kind": "$1M" if abs(p["T"] - T1) < 1 else ("round level" if p["round"] else "other level")}
                       for p in pts])
    x = alt.X("level:Q", scale=alt.Scale(type="log", nice=False, domain=[df.level.min() * 0.9, df.level.max() * 1.1]),
              axis=alt.Axis(format="$~s", title="Level (log scale)"))
    band = alt.Chart(df).mark_area(color=INK, opacity=0.10).encode(x=x, y=alt.Y("lo:Q", title="W (95% CI)",
                                                                           scale=alt.Scale(zero=False)), y2="hi:Q")
    line = alt.Chart(df).mark_line(color=INK, strokeWidth=1.5).encode(x="level:Q", y="W:Q")
    color = alt.Color("kind:N", scale=alt.Scale(domain=["$1M", "round level", "other level"], range=[ACCENT, INK, GREY]))
    marked = df[df.kind != "other level"]
    pts_ = alt.Chart(marked).mark_circle(size=50, opacity=1).encode(x="level:Q", y="W:Q", color=color,
                                                                     tooltip=["name", "W", "lo", "hi"])
    lbl = alt.Chart(marked).mark_text(dy=-10, fontSize=10, fontWeight=600).encode(x="level:Q", y="W:Q", text="name:N",
                                                                                   color=color)
    one = alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 2]).encode(y="y:Q")
    return (one + band + line + pts_ + lbl).properties(height=250)


ROBUST_LABELS = {
    "peak_hourly_high": "Peak = hourly high", "peak_hourly_close": "Peak = hourly close",
    "settled_7d": "Settled rule 7 days", "settled_30d": "Settled rule 30 days",
    "fit_window_pm0.45": "Fit window ±0.45", "fit_window_pm0.8": "Fit window ±0.8",
    "bin_width_0.025": "Bin width 0.025", "bin_width_0.1": "Bin width 0.10",
    "excluded_window_-0.10_+0.10": "Excluded window [−0.10, +0.10)", "excluded_window_-0.20_+0.15": "Excluded window [−0.20, +0.15)",
    "poly_order_2": "Polynomial order 2", "poly_order_4": "Polynomial order 4",
    "drop_supply_flagged": "Drop supply-flagged tokens", "fee_band_dummies": "Fee-band dummies (9,820 SOL)",
    "megafilter_found_only": "Screener-found tokens only", "trades_only": "Trade-sampling-only tokens",
    "union_found": "Found by trades or screener (union)",
    "strict_clean_subsample": "Strict clean subsample (SOL far from $100)",
    "secondary_dex_cohort": "Secondary DEX cohort",
    "check_nominal_1B_supply": "Check: nominal 1B supply", "check_drop_capped": "Check: drop capped tokens",
    "density_test_mccrary": "Density test (McCrary) at $1M: density ratio; standard error assumes independent tokens",
    "tier_10^k": "Tier: 10^k levels", "tier_5x10^k": "Tier: 5×10^k levels", "tier_other_round": "Tier: other round (2, 2.5, 3)",
    "tier_not_round": "Tier: not round (placebos)"}


# ---------------- home ----------------
def page_home():
    synth_banner()
    pt = P["pass_through"]
    n_lv = P["n_placebos_counted"] + 1
    st.markdown(f'<div class="kicker">{display.kicker(R)}</div>', unsafe_allow_html=True)
    st.title(display.H1)
    st.markdown(f'<div class="deck">{display.deck(R)}</div>', unsafe_allow_html=True)
    st.markdown(f'<span class="pill">Pre-registered verdict: {LEAD["verdict"]}</span>', unsafe_allow_html=True)
    st.markdown(f"""<div class="tiles">
<div class="tile"><div class="n a">≈{P['b']:.0f}</div><div class="l">more tokens peaked just under {money(T1)} than the trend predicts</div></div>
<div class="tile"><div class="n">{pt['rate']:.1%}</div><div class="l">of tokens that reached {money(display.reach_level(T1))} went past {money(T1)}; {pt['cf_rate']:.1%} expected</div></div>
<div class="tile"><div class="n">#{P['z_rank']} of {n_lv}</div><div class="l">{money(T1)}'s rank among the price levels tested, by strength of evidence</div></div>
</div>""", unsafe_allow_html=True)
    for name, c in (R.get("checks") or {}).items():      # prereg v1.4 A10: print both if the verdict word differs
        if c.get("differs_from_primary"):
            rc = R["robustness"][name]
            st.markdown(f"Under the {ROBUST_LABELS[name].removeprefix('Check: ').lower()} check the verdict is "
                        f"**{c['verdict']}** (W {rc['W']:.2f}, 95% CI {rc['ci'][0]:.2f}–{rc['ci'][1]:.2f}); "
                        f"the pre-registered primary verdict is **{P['verdict']}**.")
    if LEAD is not P:
        st.markdown('<div class="cap">Fewer than 200 tokens per side at $1M, so the pre-registered lead is the pooled '
                    'estimate; $1M and the other round levels are shown below.</div>', unsafe_allow_html=True)
        show(forest_chart())
    sel_T = st.session_state.get("level_pick", T1)
    show(chart1(sel_T))
    st.markdown(f'<div class="cap">Normalised bump ratio at {money(T1)}: <b>{P["W"]:.2f}×</b> (95% CI {P["ci"][0]:.2f}–'
                f'{P["ci"][1]:.2f}); 1.00× would mean no bump. {R["headline"].get("bound", "")} '
                f'{P["n_below"]:,} tokens peaked in the 10% just under {money(T1)} and {P["n_above"]:,} in the 10% just '
                f'over. Grey bars: tokens per 5% band of their highest market cap. Line: the trend fitted without the '
                f'bands around {money(T1)} (shaded: 95% interval). Orange: the extra tokens just under {money(T1)}.</div>',
                unsafe_allow_html=True)
    endpoint("chart1")

    st.subheader("Try another price")
    st.markdown(display.other_levels_sentence(R))
    lv = display.levels(R)
    by_T = {r["T"]: r for r in lv}
    T = st.select_slider("Price level", options=[r["T"] for r in lv], value=T1, format_func=money, key="level_pick")
    show(levels_chart(T))
    r = by_T[T]
    word = display.bump_word(r)
    more = (f"; about {abs(r['b']):.0f} {'more' if r['b'] >= 0 else 'fewer'} just under than the trend predicts"
            if r["kind"] == "$1M" else "")
    note = " Fewer than 100 tokens per side, so this level is not ranked." if r["kind"] == "placebo" and not r.get("counted") else ""
    kind = {"$1M": "the pre-registered level", "round": "a round level", "placebo": "an ordinary (placebo) level"}[r["kind"]]
    st.markdown(f'<div class="readout"><b class="w">{word}</b> at {money(T)}, {kind}: {r["W"]:.2f}× '
                f'(95% CI {r["ci"][0]:.2f}–{r["ci"][1]:.2f}). {r["n_below"]:,} tokens peaked in the 10% just under, '
                f'{r["n_above"]:,} just over{more}.{note}</div>', unsafe_allow_html=True)
    e = R["chart1"]["edges_usd"]
    st.markdown(f'<div class="cap">The marker on the chart above moves to the level you pick when it lies between '
                f'{money(e[0])} and {money(e[-1])}. The trend line and shading there always belong to {money(T1)}.</div>',
                unsafe_allow_html=True)

    st.subheader("What weakens this")
    hh, hc = R["robustness"]["peak_hourly_high"], R["robustness"]["peak_hourly_close"]
    n_el = R["cohort"]["n_eligible"]
    st.markdown(f"""<div class="cards3">
<div class="card"><h4>It depends on how the peak is measured</h4><p>With the hourly high as the peak: {hh['W']:.2f}× ({hh['ci'][0]:.2f}–{hh['ci'][1]:.2f}), {display.bump_word(hh).lower()}. With the hourly close: {hc['W']:.2f}× ({hc['ci'][0]:.2f}–{hc['ci'][1]:.2f}), {display.bump_word(hc).lower()}. The pre-registered peak is the highest traded minute close.</p></div>
<div class="card"><h4>{display.bump_word(S10)} at {S10['T']:,.0f} SOL</h4><p>{money(T1)} was about {S10['T']:,.0f} SOL. Measured in SOL the ratio is {S10['W']:.2f}× ({S10['ci'][0]:.2f}–{S10['ci'][1]:.2f}), so this cohort can't show that the dollar figure itself is what matters.</p></div>
<div class="card"><h4>Small in absolute terms</h4><p>About {P['b']:.0f} extra tokens out of {n_el:,} in the cohort ({P['b'] / n_el:.1%}).</p></div>
</div>""", unsafe_allow_html=True)
    lim = display.limits(R)
    with st.expander(f"All {len(lim)} limits"):
        st.markdown("\n".join(f"- {x}" for x in lim))
    box = display.attribution_box(R)
    if box:
        with st.expander("Pre-registered headline, verbatim"):
            st.markdown(box)
    st.markdown("")
    st.button(f"Which tokens are near {money(T1)} right now? →", on_click=go, args=("Near a wall (live)",))
    bottom_strip()


# ---------------- every test ----------------
def tab_levels():
    st.markdown("The same estimator at ordinary, non-round levels. If $1M is special, it should stand out from them.")
    show(placebo_chart())
    st.markdown('<div class="cap">Orange: $1M. Black: placebo levels with at least 100 tokens per side (ranked). '
                'Grey: fewer than 100 per side (not ranked).</div>', unsafe_allow_html=True)
    endpoint("placebos")
    if R.get("level_scan"):
        st.subheader("Every level from the data floor to $12M (descriptive)")
        show(scan_chart())
        st.markdown('<div class="cap">W and 95% CI at every 0.05 log step, plus each round level (labelled). Descriptive '
                    'only: no verdict attaches to this curve (prereg v1.4).</div>', unsafe_allow_html=True)
    st.subheader("Other round levels (Holm-adjusted family)")
    fam = pd.DataFrame([{"level": money(f["T"]), "W": round(f["W"], 2) if "W" in f else None,
                         "CI": f"{f['ci'][0]:.2f}–{f['ci'][1]:.2f}" if "ci" in f else "",
                         "p (Holm)": round(f["p_holm"], 3) if "p_holm" in f else None,
                         "verdict": f.get("verdict", f.get("error", ""))} for f in R["family"]])
    st.dataframe(fam, hide_index=True, width="stretch")


def tab_sol():
    S = R["sol"]
    st.markdown("A wall could sit at $1M or at 10,000 SOL — the same place when SOL ≈ $100. "
                f"SOL's price at peak times varied (p90/p10 = {S['solusd_p90_over_p10']:.2f}×), which gives some "
                "separation between the two.")
    rows = [("$1M, all tokens (primary)", P), ("10,000 SOL, all tokens", S["secondary_10k"])]
    for lab, key in (("R3 bounds", "r3"), ("strict bounds", "strict")):
        c = S["clean"].get(key, {})
        if "usd" in c:
            rows += [(f"$1M, clean subsample ({lab})", c["usd"]), (f"10,000 SOL, clean subsample ({lab})", c["sol"])]

    def ci_label(r, primary):
        if primary:
            return r["verdict"]
        if r.get("n_min_side", 0) < 200:
            return "below the 200-per-side floor (does not count)"
        if str(r.get("verdict_reported", "")).lower() == "not separable":   # est.clean_subsample_verdict: lowercase
            return "not separable (strict bounds disagree)"
        lo, hi = r["ci"]
        return "excess below (CI > 1)" if lo > 1 else "deficit below (CI < 1)" if hi < 1 else "no clear excess"
    df = pd.DataFrame([{"test": n, "W": round(r["W"], 2), "95% CI": f"{r['ci'][0]:.2f}–{r['ci'][1]:.2f}",
                        "tokens/side": r["n_min_side"], "result": ci_label(r, i == 0)}
                       for i, (n, r) in enumerate(rows)])
    st.dataframe(df, hide_index=True, width="stretch")
    st.markdown('<div class="cap">Only the primary row carries a pre-registered verdict (it needs the placebo rank); the '
                'others are read from their 95% CI as prereg §7 specifies. Clean subsample = tokens whose peak hour had '
                'SOL far from $100.</div>', unsafe_allow_html=True)
    fee = S["fee_14740"]
    st.markdown("**Fee-tier test (14,740 SOL):** " + (
        "not estimable under the pre-registered rules (too few bins left after excluding 10k/20k/25k SOL windows)."
        if fee.get("infeasible") else f"W = {fee['W']:.2f} (95% CI {fee['ci'][0]:.2f}–{fee['ci'][1]:.2f})."))
    st.markdown(f"**Attribution:** `{S['attribution']}` · SOL price spread at peak times (p90/p10): "
                f"{S['solusd_p90_over_p10']:.2f}×")
    endpoint("sol")


def tab_pass():
    st.markdown("Of tokens that got within ~10% of a level, how many went on to reach it? Base rates, with 95% Wilson "
                "intervals — not forecasts.")
    pt = P["pass_through"]
    st.metric(f"At {money(T1)}: reached {money(T1)} after reaching {money(display.reach_level(T1))}", f"{pt['rate']:.1%}",
              help=f"{pt['k']:,} of {pt['n']:,} tokens; 95% CI {pt['lo']:.1%}–{pt['hi']:.1%}")
    st.markdown(f'<div class="cap">95% CI {pt["lo"]:.1%}–{pt["hi"]:.1%} · rate implied by the smooth curve (no wall): '
                f'{pt["cf_rate"]:.1%}</div>', unsafe_allow_html=True)
    near = sorted([r for r in R["placebos"] if r.get("counted")], key=lambda r: abs(np.log(r["T"] / T1)))[:10]
    rows = [{"level": money(T1), **pt}] + [{"level": money(r["T"]), **r["pass_through"]} for r in near] + \
           [{"level": money(f["T"]), **f["pass_through"]} for f in R["family"] if "pass_through" in f]
    df = pd.DataFrame(rows)
    ch = alt.Chart(df).mark_circle(size=60, opacity=1, color=INK).encode(
        y=alt.Y("level:N", sort=None, title=None), x=alt.X("rate:Q", axis=alt.Axis(format=".1%"), title="Pass-through rate",
                                                         scale=alt.Scale(zero=False)))
    eb = alt.Chart(df).mark_rule(color=INK).encode(y=alt.Y("level:N", sort=None), x="lo:Q", x2="hi:Q")
    hi = alt.Chart(df[df.level == money(T1)]).mark_circle(size=120, opacity=1, color=ACCENT).encode(
        y=alt.Y("level:N", sort=None), x="rate:Q")
    show((eb + ch + hi).properties(height=28 * len(df)))
    endpoint("chart1")


def tab_robust():
    st.markdown("Every pre-registered robustness run (prereg §9), the roundness tiers (§5.6), the density test (§5.7), "
                "a supply check (nominal 1B supply) and a capped-search check, all at $1M unless noted. "
                "None of them is used to set the verdict. Two (hourly high, hourly close) do not show the excess.")
    rob = R.get("robustness") or {}

    def shown(r):
        return "W" in r and not r.get("too_few_tokens")
    rows = [{"run": ROBUST_LABELS.get(k, k.replace("month_", "Cohort month ")),
             "W": round(r["W"], 2) if shown(r) else None,
             "95% CI": f"{r['ci'][0]:.2f}–{r['ci'][1]:.2f}" if shown(r) else "",
             "tokens/side": r.get("n_min_side"),
             "note": ("too few tokens" if r.get("too_few_tokens") else r.get("not_run") or r.get("error") or "")}
            for k, r in rob.items()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.markdown('<div class="cap">W = 1 means no wall. Rows with fewer than 100 tokens per side show \'too few tokens\'. '
                'The ±0.8 fit-window row is identical to the primary by construction and is not counted in the sentence '
                'below. Tiers pool ln W across levels (inverse-variance); tier CIs treat levels as independent, but '
                'placebo levels share tokens, so those CIs are too narrow. The density test compares the density just '
                'below and just above $1M (local linear, bandwidth 0.30).</div>', unsafe_allow_html=True)
    sd = R.get("supply_flagged_distribution")
    if sd and sd.get("n_flagged"):
        q = sd["quantiles"]
        st.markdown(f'<div class="cap">Supply-flagged tokens (descriptive): {sd["n_flagged"]:,} with on-chain supply ≠ 1B. '
                    f'Supply / 1B: median {q["p50"]:.3f}, p05 {q["p05"]:.3f}, p95 {q["p95"]:.3f}; '
                    f'{sd["share_above_1"]:.1%} above 1B.</div>', unsafe_allow_html=True)
    if R.get("robustness_summary"):
        st.markdown(f"**{R['robustness_summary']['sentence']}**")
    endpoint("chart1")


def page_tests():
    synth_banner()
    st.header("Every test")
    t1, t2, t3, t4 = st.tabs(["Other levels", "USD vs SOL", "Pass-through", "Robustness"])
    with t1:
        tab_levels()
    with t2:
        tab_sol()
    with t3:
        tab_pass()
    with t4:
        tab_robust()
    bottom_strip()


# ---------------- live ----------------
@st.cache_data(ttl=300, show_spinner=False)
def _near_wall_cached(key):
    return live.near_wall(key)


@st.cache_data(ttl=300, show_spinner=False)
def _check_cached(key, mint):
    return live.check_token(key, mint)


def _key():
    try:
        sec = st.secrets
    except Exception:
        sec = None
    return live.get_key(sec, os.environ)


def static_rate_text():
    pt = P["pass_through"]
    return (f"In the Aug–Oct 2026 cohort, {pt['rate']:.1%} of tokens that reached {money(display.reach_level(T1))} went "
            f"on to reach {money(T1)} (95% CI {pt['lo']:.1%}–{pt['hi']:.1%}).")


def page_live():
    st.header("Near a wall (live)")
    st.markdown("**Base rate, not a forecast, not advice.**")
    key = _key()
    rows = _near_wall_cached(key) if key else None
    if not rows:
        card("Live list is off right now",
             f"No live CoinGecko data is connected to this copy of the app. {static_rate_text()} {LIVE_CAVEAT}",
             f'<div class="endpoint" style="margin-top:.5rem">Endpoint when on: {R["endpoints"]["live"]}</div>')
        bottom_strip()
        return
    df = pd.DataFrame(rows)
    rates = {money(T1): P["pass_through"]} | {money(f["T"]): f.get("pass_through") for f in R["family"]}
    df["cohort base rate"] = df.wall.map(lambda w: f"{rates[w]['rate']:.1%} ({rates[w]['lo']:.1%}–{rates[w]['hi']:.1%})"
                                         if rates.get(w) else "")
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"fdv_usd": st.column_config.NumberColumn("market cap (USD)", format="$%.0f"),
                                "gap_to_wall_pct": st.column_config.NumberColumn("gap to wall", format="%.1f%%")})
    st.markdown('<div class="cap">PumpSwap tokens whose market cap (price × total supply) is within 10% below a wall; '
                f'top 20 per wall by 24h volume; refreshed at most every 5 minutes. {LIVE_CAVEAT}</div>',
                unsafe_allow_html=True)
    endpoint("live")
    bottom_strip()


def page_check():
    st.header("Check a token")
    st.markdown("Paste a Solana token mint address. Market cap = CoinGecko price × on-chain supply (Solana RPC).")
    mint = st.text_input("Token mint address", max_chars=44).strip()
    key = _key()
    if not mint:
        st.markdown('<div class="cap">Base rate, not a forecast, not advice.</div>', unsafe_allow_html=True)
        bottom_strip()
        return
    if not key:
        card("Live lookup is off right now",
             f"No live CoinGecko data is connected to this copy of the app. {static_rate_text()} {BASE_RATE_CAVEAT}")
        bottom_strip()
        return
    d = _check_cached(key, mint)
    if not d:
        card("Couldn't fetch that token", "Check the address and try again.")
        bottom_strip()
        return
    st.metric(f"{d['name']} ({d['symbol']}) market cap", f"${d['mcap_usd']:,.0f}", help=f"supply from {d['supply_source']}")
    nw = live.next_wall(d["mcap_usd"])
    if nw:
        name, T = nw
        rate = P["pass_through"] if name == money(T1) else next((f.get("pass_through") for f in R["family"] if money(f["T"]) == name), None)
        st.markdown(f"Next wall: **{name}**, {100 * (T / d['mcap_usd'] - 1):.1f}% above.")
        if rate and d["mcap_usd"] >= display.reach_level(T):      # base rate only for tokens already past ~0.905 × wall
            st.markdown(f"In the Aug–Oct 2026 cohort, {rate['rate']:.1%} of tokens whose all-time high reached "
                        f"{money(display.reach_level(T))} also had an all-time high above {name} (95% CI "
                        f"{rate['lo']:.1%}–{rate['hi']:.1%}). {BASE_RATE_CAVEAT}")
    st.markdown('<div class="cap">Base rate, not a forecast, not advice.</div>', unsafe_allow_html=True)
    endpoint("check")
    bottom_strip()


# ---------------- method ----------------
def page_method():
    N_PLC_COUNTED = sum(1 for p in R["placebos"] if p.get("counted"))
    N_PLC_UNFIT = sum(1 for p in R["placebos"] if "error" in p)
    st.header("Method & limits")
    st.markdown(f"""
**Pre-registered** before any peak was looked at: [`prereg-v1`]({REPO}/tree/prereg-v1) and amendments
[`prereg-v1.1`]({REPO}/tree/prereg-v1.1), [`prereg-v1.2`]({REPO}/tree/prereg-v1.2),
[`prereg-v1.3`]({REPO}/tree/prereg-v1.3) and [`prereg-v1.4`]({REPO}/tree/prereg-v1.4) (`notes/prereg.md`).
v1.4 was tagged after the blinded count (split-free counts only) and before any peak was opened; it also records
the one budget deviation (CoinGecko call cap 150k → 215k).

**Cohort.** Every pump.fun → PumpSwap graduation between 1 Aug and 31 Oct 2026, read from the pump.fun `migrate` and
`migrate_v2` instructions on Solana; a deterministic hash subsample of about 100k is priced (CoinGecko call budget). CoinGecko's pool screener (megafilter) and
CoinGecko trade-history sampling are used only as coverage checks: {R["cohort"].get("coverage_text", "")}

**Peak.** Each token's highest 1-minute close with at least $500 traded in that minute (CoinGecko pool OHLCV),
× total supply from Solana RPC `getTokenSupply`. A token counts only once its peak is settled (no new high in the
last 14 days, or now ≥50% below it).

**Estimator.** Counts of peaks in 5% bins of log market cap; a smooth cubic fitted away from $1M gives the
counterfactual; the headline compares just-below/just-above $1M with what the curve predicts. 2,000 bootstrap
resamples of tokens clustered by launch day. Checks: {N_PLC_COUNTED} placebo levels ({N_PLC_UNFIT} more could not be fitted), $500k/$5M/$10M (Holm), SOL-denominated version.

**Limitations.**
- Market cap is price × *total* supply (as trading screens show it), measured at the snapshot, not at the peak.
- One pool per token (the PumpSwap migration pool); a high printed elsewhere is missed.
- Only pump.fun graduates; other launchpads may behave differently.
- $1M ≈ 10,000 SOL when SOL ≈ $100: see *Every test → USD vs SOL*.
- Descriptive base rates. **Not financial advice.**
""")
    st.subheader("Headline text as generated")
    st.markdown('<div class="cap">The code\'s automatic headline for this outcome, shown once as generated. It is not the '
                'finding: it overstates the clean-subsample result (\'Not enough tokens to tell\'). The home page leads '
                'with the primary verdict and quotes the pre-registered §7 headline instead (deviation recorded in '
                'notes/prereg.md, 11 Dec).</div>', unsafe_allow_html=True)
    g = display.as_generated(R)
    st.markdown("\n".join(f"- **{k} (as generated):** {v}" for k, v in g.items() if v))
    bottom_strip()


page = st.sidebar.radio("Page", PAGES, key="page")
st.sidebar.markdown(f"[Code & pre-registration]({REPO})")
{"The $1M Wall": page_home, "Near a wall (live)": page_live, "Check a token": page_check, "Every test": page_tests,
 "Method & limits": page_method}[page]()
