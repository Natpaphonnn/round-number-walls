"""The $1M Wall — Streamlit app. Main pages read committed aggregates only (results/aggregates.json, or the
SYNTHETIC demo file before final results exist). Live pages use a CoinGecko key from st.secrets and fall back
to static results if it is missing or expired."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import altair as alt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from rnw import display, aggregates, live  # noqa: E402

ACCENT = "#C2410C"
GREY = "#A8A29E"
INK = "#1C1917"
REPO = "https://github.com/Natpaphonnn/round-number-walls"
ATTRIB = "Data by [CoinGecko API](https://www.coingecko.com/en/api)"
PAGES = ["The $1M Wall", "Placebo check", "USD vs SOL", "Pass-through rates", "Robustness", "Near a wall (live)",
         "Check a token", "Method & limitations"]

st.set_page_config(page_title="The $1M Wall", page_icon="🧱", layout="centered")
st.markdown(f"""<style>
.big {{font-size:4.2rem;font-weight:700;color:{ACCENT};line-height:1;margin:0.2rem 0 0.1rem 0}}
.ci {{font-size:1.05rem;color:#57534E}}
.kicker {{text-transform:uppercase;letter-spacing:.08em;font-size:.8rem;color:{ACCENT};font-weight:700}}
.strip {{font-size:.82rem;color:#57534E;border-top:1px solid #D6D3D1;padding-top:.5rem;margin-top:1.2rem}}
.synth {{background:#FEF3C7;border:1px solid #F59E0B;padding:.4rem .7rem;border-radius:4px;font-size:.85rem}}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load_results():
    return aggregates.load()


R, IS_REAL = load_results()
P = R["primary"]
LEAD = R["pooled"] if R.get("lead") == "pooled" and R.get("pooled") else P


BASE_RATE_CAVEAT = "This describes past all-time highs. It says nothing about where this token goes next."


def money(v):
    return f"${v/1e6:.3g}M" if v >= 1e6 else f"${v/1e3:.0f}k"


def endpoint(key):
    st.caption(f"Endpoint: {R['endpoints'][key]}")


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


# ---------------- charts ----------------
def chart1():
    c1, curve = R["chart1"], P["curve"]
    e = np.array(c1["edges_usd"])
    bars = pd.DataFrame({"lo": e[:-1], "hi": e[1:], "obs": c1["obs"]})
    ce = np.exp(np.array(curve["edges"]))
    cf = pd.DataFrame({"lo": ce[:-1], "hi": ce[1:], "cf": curve["cf"], "cf_lo": curve["cf_lo"],
                       "cf_hi": curve["cf_hi"], "own": curve["own"], "obs": curve["obs"]})
    cf["mid"] = np.sqrt(cf.lo * cf.hi)
    exc = cf[cf.own & (cf.hi <= 1e6 * 1.0001) & (cf.obs > cf.cf)]
    x = alt.X("lo:Q", scale=alt.Scale(type="log", domain=[300_000, 3_000_000]),
              axis=alt.Axis(title="Peak market cap (USD, log scale)", format="$~s", values=[3e5, 5e5, 1e6, 2e6, 3e6]))
    base_bars = alt.Chart(bars).mark_rect(color=GREY, opacity=0.55).encode(
        x=x, x2="hi:Q", y=alt.Y("obs:Q", title="Tokens per bin"), y2=alt.datum(0),
        tooltip=[alt.Tooltip("lo:Q", format="$,.0f", title="from"), alt.Tooltip("hi:Q", format="$,.0f", title="to"),
                 alt.Tooltip("obs:Q", title="tokens")])
    excess = alt.Chart(exc).mark_rect(color=ACCENT, opacity=0.9).encode(x="lo:Q", x2="hi:Q", y="obs:Q", y2="cf:Q")
    band = alt.Chart(cf).mark_area(color=INK, opacity=0.12).encode(x="mid:Q", y="cf_lo:Q", y2="cf_hi:Q")
    line = alt.Chart(cf).mark_line(color=INK, strokeWidth=2).encode(x="mid:Q", y="cf:Q")
    rule = alt.Chart(pd.DataFrame({"x": [1e6]})).mark_rule(color=ACCENT, strokeDash=[4, 3], strokeWidth=2).encode(x="x:Q")
    return (base_bars + band + line + excess + rule).properties(
        title=alt.TitleParams(display.chart_title(R), anchor="start", fontSize=16), height=340)


def placebo_chart():
    rows = [r for r in R["placebos"] if "W" in r]
    df = pd.DataFrame([{"level": r["T"], "W": r["W"], "lo": r["ci"][0], "hi": r["ci"][1], "z": r["z"],
                        "kind": "placebo" if r.get("counted") else "not ranked (<100/side)"} for r in rows]
                      + [{"level": 1e6, "W": P["W"], "lo": P["ci"][0], "hi": P["ci"][1], "z": P["z"], "kind": "$1M"}])
    x = alt.X("level:Q", scale=alt.Scale(type="log"), axis=alt.Axis(format="$~s", title="Level (log scale)"))
    color = alt.Color("kind:N", scale=alt.Scale(domain=["$1M", "placebo", "not ranked (<100/side)"],
                                                range=[ACCENT, INK, GREY]), legend=alt.Legend(orient="bottom", title=None))
    err = alt.Chart(df).mark_rule().encode(x=x, y=alt.Y("lo:Q", title="Normalised wall ratio W (95% CI)", scale=alt.Scale(zero=False)), y2="hi:Q", color=color)
    pts = alt.Chart(df).mark_point(filled=True, size=70).encode(x=x, y="W:Q", color=color,
                                                                tooltip=["level", "W", "lo", "hi", "z"])
    one = alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 2]).encode(y="y:Q")
    return (one + err + pts).properties(height=300, title=alt.TitleParams(
        f"$1M ranks #{P['z_rank']} of {P['n_placebos_counted'] + 1} on z = ln W / SE", anchor="start"))


def forest_chart():
    rows = [{"level": "$1M", "W": P["W"], "lo": P["ci"][0], "hi": P["ci"][1]}] + \
           [{"level": money(f["T"]), "W": f["W"], "lo": f["ci"][0], "hi": f["ci"][1]} for f in R["family"] if "W" in f] + \
           [{"level": "pooled", "W": LEAD["W"], "lo": LEAD["ci"][0], "hi": LEAD["ci"][1]}]
    df = pd.DataFrame(rows)
    y = alt.Y("level:N", sort=None, title=None)
    col = alt.condition(alt.datum.level == "pooled", alt.value(ACCENT), alt.value(INK))
    return (alt.Chart(df).mark_rule().encode(y=y, x=alt.X("lo:Q", title="W (95% CI)"), x2="hi:Q", color=col)
            + alt.Chart(df).mark_point(filled=True, size=70).encode(y=y, x="W:Q", color=col)
            + alt.Chart(pd.DataFrame({"x": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 2]).encode(x="x:Q")
            ).properties(height=30 * len(df))


def scan_chart():
    pts = [p for p in R["level_scan"]["points"] if "W" in p]
    df = pd.DataFrame([{"level": p["T"], "W": p["W"], "lo": p["ci"][0], "hi": p["ci"][1],
                        "kind": "$1M" if abs(p["T"] - 1e6) < 1 else ("round level" if p["round"] else "other level")}
                       for p in pts])
    x = alt.X("level:Q", scale=alt.Scale(type="log"), axis=alt.Axis(format="$~s", title="Level (log scale)"))
    band = alt.Chart(df).mark_area(color=INK, opacity=0.12).encode(x=x, y=alt.Y("lo:Q", title="W (95% CI)",
                                                                           scale=alt.Scale(zero=False)), y2="hi:Q")
    line = alt.Chart(df).mark_line(color=INK, strokeWidth=1.5).encode(x=x, y="W:Q")
    color = alt.Color("kind:N", scale=alt.Scale(domain=["$1M", "round level", "other level"], range=[ACCENT, INK, GREY]),
                      legend=alt.Legend(orient="bottom", title=None))
    pts_ = alt.Chart(df[df.kind != "other level"]).mark_point(filled=True, size=60).encode(
        x=x, y="W:Q", color=color, tooltip=["level", "W", "lo", "hi"])
    one = alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color=GREY, strokeDash=[2, 2]).encode(y="y:Q")
    return (one + band + line + pts_).properties(height=260)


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


def page_robust():
    synth_banner()
    st.header("Robustness")
    st.write("Every pre-registered robustness run (prereg §9), the roundness tiers (§5.6), the density test (§5.7), "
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
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.caption("W = 1 means no wall. Rows with fewer than 100 tokens per side show 'too few tokens'. The ±0.8 "
               "fit-window row is identical to the primary by construction and is not counted in the sentence below. "
               "Tiers pool ln W "
               "across levels (inverse-variance); tier CIs treat levels as independent, but placebo levels share "
               "tokens, so those CIs are too narrow. The density test compares the density just below and just "
               "above $1M (local linear, bandwidth 0.30).")
    sd = R.get("supply_flagged_distribution")
    if sd and sd.get("n_flagged"):
        q = sd["quantiles"]
        st.caption(f"Supply-flagged tokens (descriptive): {sd['n_flagged']:,} with on-chain supply ≠ 1B. "
                   f"Supply / 1B: median {q['p50']:.3f}, p05 {q['p05']:.3f}, p95 {q['p95']:.3f}; "
                   f"{sd['share_above_1']:.0%} above 1B.")
    if R.get("robustness_summary"):
        st.markdown(f"**{R['robustness_summary']['sentence']}**")
    endpoint("chart1")
    bottom_strip()


# ---------------- pages ----------------
def page_home():
    synth_banner()
    st.title("The $1M Wall")
    st.markdown("*Do Solana tokens really peak just below $1M?*")
    where = "pooled over $500k, $1M, $5M, $10M" if LEAD is not P else "at $1M"
    st.markdown(f'<div class="kicker">Verdict: {LEAD["verdict"]}</div>'
                f'<div class="big">{LEAD["W"]:.2f}×</div><div class="ci">normalised wall ratio {where} · 95% CI '
                f'{LEAD["ci"][0]:.2f}–{LEAD["ci"][1]:.2f}</div>', unsafe_allow_html=True)
    if R["headline"].get("bound"):
        st.markdown(f"**{R['headline']['bound']}**")
    st.markdown(f"#### {display.chart_title(R)}")
    box = display.attribution_box(R)
    if box:
        st.info(box)
    with st.container(border=True):
        st.markdown("**Limits**\n\n" + "\n".join(f"- {x}" for x in display.limits(R)))
    for name, c in (R.get("checks") or {}).items():      # prereg v1.4 A10: print both if the verdict word differs
        if c.get("differs_from_primary"):
            rc = R["robustness"][name]
            st.markdown(f"Under the {ROBUST_LABELS[name].removeprefix('Check: ').lower()} check the verdict is "
                        f"**{c['verdict']}** (W {rc['W']:.2f}, 95% CI {rc['ci'][0]:.2f}–{rc['ci'][1]:.2f}); "
                        f"the pre-registered primary verdict is **{P['verdict']}**.")
    if LEAD is not P:
        st.caption("Fewer than 200 tokens per side at $1M, so the pre-registered lead is the pooled estimate; "
                   "$1M and the other round levels are shown below.")
        st.altair_chart(forest_chart(), use_container_width=True)
    st.altair_chart(chart1(), use_container_width=True)
    endpoint("chart1")
    st.caption(f"Grey bars: tokens whose all-time-high market cap fell in each 5% bin. Line: the smooth curve fitted "
               f"away from $1M (band: 95% bootstrap CI). Orange: excess just below $1M. W compares just-below/just-above "
               f"with what the curve predicts; the raw ratio ({P['raw_ratio']:.2f}) is not the headline because a "
               f"falling distribution makes it >1 even with no wall.")
    bottom_strip()


def page_placebos():
    synth_banner()
    st.header("Placebo check")
    st.write("The same estimator at ordinary, non-round levels. If $1M is special, it should stand out from them.")
    st.altair_chart(placebo_chart(), use_container_width=True)
    endpoint("placebos")
    fam = pd.DataFrame([{"level": money(f["T"]), "W": round(f["W"], 2) if "W" in f else None, "CI": f"{f['ci'][0]:.2f}–{f['ci'][1]:.2f}" if "ci" in f else "",
                         "p (Holm)": round(f["p_holm"], 3) if "p_holm" in f else None, "verdict": f.get("verdict", f.get("error", ""))} for f in R["family"]])
    if R.get("level_scan"):
        st.subheader("Every level from the data floor to $12M (descriptive)")
        st.altair_chart(scan_chart(), use_container_width=True)
        st.caption("W and 95% CI at every 0.05 log step, plus each round level. Descriptive only: no verdict "
                   "attaches to this curve (prereg v1.4).")
    st.subheader("Other round levels (Holm-adjusted family)")
    st.dataframe(fam, hide_index=True, use_container_width=True)
    bottom_strip()


def page_sol():
    synth_banner()
    S = R["sol"]
    st.header("USD vs SOL")
    st.write("A wall could sit at $1M or at 10,000 SOL — the same place when SOL ≈ $100. "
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
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.caption("Only the primary row carries a pre-registered verdict (it needs the placebo rank); the others are "
               "read from their 95% CI as prereg §7 specifies. Clean subsample = tokens whose peak hour had SOL far from $100.")
    fee = S["fee_14740"]
    st.markdown(f"**Fee-tier test (14,740 SOL):** " + (
        "not estimable under the pre-registered rules (too few bins left after excluding 10k/20k/25k SOL windows)."
        if fee.get("infeasible") else f"W = {fee['W']:.2f} (95% CI {fee['ci'][0]:.2f}–{fee['ci'][1]:.2f})."))
    st.markdown(f"**Attribution:** `{S['attribution']}` · SOL price spread at peak times (p90/p10): "
                f"{S['solusd_p90_over_p10']:.2f}×")
    endpoint("sol")
    bottom_strip()


def page_pass():
    synth_banner()
    st.header("Pass-through rates")
    st.write("Of tokens that got within ~10% of a level, how many went on to reach it? Base rates, with 95% Wilson "
             "intervals — not forecasts.")
    pt = P["pass_through"]
    st.metric("At $1M: reached $1M after reaching $905k", f"{pt['rate']:.1%}",
              help=f"{pt['k']:,} of {pt['n']:,} tokens; 95% CI {pt['lo']:.1%}–{pt['hi']:.1%}")
    st.caption(f"95% CI {pt['lo']:.1%}–{pt['hi']:.1%} · rate implied by the smooth curve (no wall): {pt['cf_rate']:.1%}")
    near = sorted([r for r in R["placebos"] if r.get("counted")], key=lambda r: abs(np.log(r["T"] / 1e6)))[:10]
    rows = [{"level": "$1M", **pt}] + [{"level": money(r["T"]), **r["pass_through"]} for r in near] + \
           [{"level": money(f["T"]), **f["pass_through"]} for f in R["family"] if "pass_through" in f]
    df = pd.DataFrame(rows)
    ch = alt.Chart(df).mark_point(filled=True, size=60, color=INK).encode(
        y=alt.Y("level:N", sort=None, title=None), x=alt.X("rate:Q", axis=alt.Axis(format="%"), title="Pass-through rate"))
    eb = alt.Chart(df).mark_rule(color=INK).encode(y=alt.Y("level:N", sort=None), x="lo:Q", x2="hi:Q")
    hi = alt.Chart(df[df.level == "$1M"]).mark_point(filled=True, size=120, color=ACCENT).encode(y=alt.Y("level:N", sort=None), x="rate:Q")
    st.altair_chart((eb + ch + hi).properties(height=28 * len(df)), use_container_width=True)
    endpoint("chart1")
    bottom_strip()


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


def page_live():
    st.header("Near a wall (live)")
    st.markdown("**Base rate, not a forecast, not advice.**")
    key = _key()
    rows = _near_wall_cached(key) if key else None
    if not rows:
        st.info("Live data unavailable (no API key configured, or the key has expired). Showing static results only.")
        page_pass_static()
        endpoint("live")
        bottom_strip()
        return
    df = pd.DataFrame(rows)
    rates = {"$1M": P["pass_through"]} | {money(f["T"]): f.get("pass_through") for f in R["family"]}
    df["cohort base rate"] = df.wall.map(lambda w: f"{rates[w]['rate']:.1%} ({rates[w]['lo']:.1%}–{rates[w]['hi']:.1%})"
                                                if rates.get(w) else "")
    st.dataframe(df, hide_index=True, use_container_width=True,
                 column_config={"fdv_usd": st.column_config.NumberColumn("market cap (USD)", format="$%.0f"),
                                "gap_to_wall_pct": st.column_config.NumberColumn("gap to wall", format="%.1f%%")})
    st.caption("PumpSwap tokens whose market cap (price × total supply) is within 10% below a wall; top 20 per wall "
               f"by 24h volume; refreshed at most every 5 minutes. {BASE_RATE_CAVEAT}")
    endpoint("live")
    bottom_strip()


def page_pass_static():
    pt = P["pass_through"]
    st.write(f"Historically, {pt['rate']:.1%} of tokens that reached ~$905k went on to reach $1M "
             f"(95% CI {pt['lo']:.1%}–{pt['hi']:.1%}).")


def page_check():
    st.header("Check a token")
    st.write("Paste a Solana token mint address. Market cap = CoinGecko price × on-chain supply (Solana RPC).")
    mint = st.text_input("Token mint address", max_chars=44).strip()
    key = _key()
    if not mint:
        st.caption("Base rate, not a forecast, not advice.")
        bottom_strip()
        return
    if not key:
        st.info("Live lookup unavailable (no API key configured). Static results only.")
        page_pass_static()
        bottom_strip()
        return
    d = _check_cached(key, mint)
    if not d:
        st.warning("Couldn't fetch that token (check the address).")
        bottom_strip()
        return
    st.metric(f"{d['name']} ({d['symbol']}) market cap", f"${d['mcap_usd']:,.0f}", help=f"supply from {d['supply_source']}")
    nw = live.next_wall(d["mcap_usd"])
    if nw:
        name, T = nw
        rate = P["pass_through"] if name == "$1M" else next((f.get("pass_through") for f in R["family"] if money(f["T"]) == name), None)
        st.write(f"Next wall: **{name}**, {100 * (T / d['mcap_usd'] - 1):.1f}% above.")
        if rate and d["mcap_usd"] >= 0.905 * T:      # base rate only for tokens already past ~0.905 × wall
            st.write(f"In the Aug–Oct 2026 cohort, {rate['rate']:.1%} of tokens whose all-time high reached "
                     f"{money(0.905 * T)} also had an all-time high above {name} (95% CI {rate['lo']:.1%}–"
                     f"{rate['hi']:.1%}). {BASE_RATE_CAVEAT}")
    st.caption("Base rate, not a forecast, not advice.")
    endpoint("check")
    bottom_strip()


def page_method():
    N_PLC_COUNTED = sum(1 for p in R["placebos"] if p.get("counted"))
    N_PLC_UNFIT = sum(1 for p in R["placebos"] if "error" in p)
    st.header("Method & limitations")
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
- $1M ≈ 10,000 SOL when SOL ≈ $100: see *USD vs SOL*.
- Descriptive base rates. **Not financial advice.**
""")
    st.subheader("Headline text as generated")
    st.caption("The code's automatic headline for this outcome, shown once as generated. It is not the finding: it "
               "overstates the clean-subsample result ('Not enough tokens to tell'). The home page leads with the "
               "primary verdict and quotes the pre-registered §7 headline instead (deviation recorded in "
               "notes/prereg.md, 11 Dec).")
    g = display.as_generated(R)
    st.markdown("\n".join(f"- **{k} (as generated):** {v}" for k, v in g.items() if v))
    bottom_strip()


page = st.sidebar.radio("Page", PAGES, key="page")
st.sidebar.markdown(f"[Code & pre-registration]({REPO})")
{"The $1M Wall": page_home, "Placebo check": page_placebos, "USD vs SOL": page_sol,
 "Pass-through rates": page_pass, "Robustness": page_robust, "Near a wall (live)": page_live, "Check a token": page_check,
 "Method & limitations": page_method}[page]()
