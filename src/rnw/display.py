"""Display text built from results/aggregates.json (no analysis; arithmetic on stored aggregates only).

After the results, the generated "neither" headline strings were found to overstate the clean-subsample result
(deviation recorded in notes/prereg.md, 11 Dec). The page therefore leads with the primary verdict (§6.2) and quotes
the §7 attribution headline verbatim in a labelled box. The generated strings are shown once on the Method page,
labelled "as generated"."""
from __future__ import annotations

import math

from . import headline as hl

PRICED_OF = 100_020          # hash-subsample size (blinded_counts.json "sampling.n_sampled")
SECTION7_NEITHER = "The $1M wall is a myth"     # prereg §7 table, 'Neither' row (verbatim)


def _ci(r, d=2):
    return f"{r['ci'][0]:.{d}f}–{r['ci'][1]:.{d}f}"


def _money(T):
    return f"${T / 1e3:.0f}k" if T < 1e6 else f"${T / 1e6:.2f}M"


def lead(R):
    return R["pooled"] if R.get("lead") == "pooled" and R.get("pooled") else R["primary"]


def chart_title(R) -> str:
    """Verdict-only chart title (e.g. the weak_wall one), not the attribution variant."""
    L = lead(R)
    return hl._make_headline(L["verdict"], L["W"], tuple(L["ci"]), L["n_min_side"], None,
                             pooled=R.get("lead") == "pooled").chart_title


def attribution_box(R) -> str | None:
    """Labelled quote of the pre-registered §7 attribution headline, with its reason."""
    S = R["sol"]
    a = S.get("attribution")
    if a != "neither":
        return None
    cu, s10 = S["clean"]["r3"]["usd"], S["secondary_10k"]
    tell = "too few to tell" if cu.get("verdict") == "Not enough tokens to tell" else cu.get("verdict", "").lower()
    return (f"Pre-registered attribution headline (§7, 'neither'): '{SECTION7_NEITHER}.' The excess was not "
            f"confirmed where $1M and 10,000 SOL are far apart ({cu['W']:.2f}×, {_ci(cu)}, {cu['n_min_side']} tokens "
            f"per side: {tell}), and there is none at 10,000 SOL ({s10['W']:.2f}×, {_ci(s10)}).")


def peak_definition(R) -> str:
    rb = R["robustness"]
    hh, hc = rb["peak_hourly_high"], rb["peak_hourly_close"]
    return (f"Peak definition: the excess appears with the pre-registered peak (highest traded minute close) but not "
            f"with hourly highs ({hh['W']:.2f}×, {_ci(hh)}) or hourly closes ({hc['W']:.2f}×, {_ci(hc)}).")


def limits(R) -> list[str]:
    """FABLE results review Q3 items 3-9 plus the peak-definition result. Items whose inputs are absent (e.g. in
    synthetic aggregates) are left out."""
    out = []
    for item in _limit_items(R):
        try:
            out.append(item())
        except (KeyError, TypeError, IndexError, ValueError):
            pass
    return out


def _limit_items(R):
    P, S, rb = R["primary"], R["sol"], R.get("robustness") or {}

    def strict():
        st = S["clean"]["strict"]["sol"]
        return (f"The strict SOL subsample at 10,000 SOL gives {st['W']:.2f}× ({_ci(st)}) from {st['n_min_side']} "
                f"tokens per side. It does not count: the pre-registered floor is 200 per side.")

    def placebos():
        counted = [p for p in R["placebos"] if p.get("counted")]
        excl = [p for p in counted if p["ci"][0] > 1 or p["ci"][1] < 1]
        return (f"{len(excl)} of {len(counted)} counted placebos have CIs excluding 1 ("
                + ", ".join(f"{_money(p['T'])} {p['W']:.2f}" for p in sorted(excl, key=lambda p: p["T"]))
                + f"). The CI understates the method's noise; the rank (#{P['z_rank']} of "
                  f"{P['n_placebos_counted'] + 1}) is the safer reading.")

    def mass():
        return (f"The excess below $1M is about {P['b']:.0f} tokens; the shortfall above is only about {P['m']:.0f}. "
                f"It is extra mass below, not a matching hole above.")

    def priced():
        n = R["cohort"]["n_pools"]
        return f"{n:,} of {PRICED_OF:,} sampled pools were priced ({PRICED_OF - n} daily-data errors)."

    def supply():
        sd = R["supply_flagged_distribution"]
        return (f"{sd['share_above_1']:.1%} of supply-flagged tokens have supply above 1B (max {sd['max']:.1f}B), so "
                f"§1.5's \"supply ≤ 1B\" is not exact.")

    def unfit():
        n_unfit = sum(1 for p in R["placebos"] if "error" in p)
        fee = "The 14,740 SOL fee test and " if S["fee_14740"].get("infeasible") else ""
        return f"{fee}{n_unfit} of the {len(R['placebos'])} placebos could not be fitted."

    def boot():
        failed = rb["drop_supply_flagged"]["error"]
        pct = failed.split("%")[0] + "%"
        nom = rb["check_nominal_1B_supply"]
        return (f"§5.4's \">1% bad draws\" rule was applied per run: 'drop supply-flagged tokens' had {pct} bad draws "
                f"and is reported as failed (cause not known). With nominal 1B supply the ratio is {nom['W']:.2f}× "
                f"({_ci(nom)}).")

    return [lambda: peak_definition(R), strict, placebos, mass, priced, supply, unfit, boot]


def as_generated(R) -> dict:
    H = R["headline"]
    return {k: H.get(k) for k in ("title", "kicker", "sentence", "chart_title")}


BANNED = ("real", "resistance", "stall")


def banned_words(text: str) -> list[str]:
    import re
    return [w for w in BANNED if re.search(rf"\b{w}\b", text, flags=re.I)]
