"""Headline text chosen mechanically from the pre-registered verdicts (prereg §6.2, §7, Amendment v1.1 A1).
No free text: every string a reader sees on the first screen comes from here."""
from __future__ import annotations

import math
from dataclasses import dataclass

VERDICTS = ("Wall", "Weak wall", "No meaningful wall (Myth)", "Reverse", "Not enough tokens to tell")
ATTRIBUTIONS = ("usd_only", "sol_only", "both", "neither", "not_separable", None)


@dataclass(frozen=True)
class Headline:
    key: str          # stable id used by tests, README and the X thread
    title: str        # page title
    kicker: str       # one line above the number
    sentence: str     # the finding, one sentence
    chart_title: str  # Chart 1 title (states the finding)
    bound: str = ""   # second line, read from the CI upper bound (prereg v1.4)


def _fmt(w: float) -> str:
    return f"{w:.2f}"


def attribution(usd_wall: bool, sol_wall: bool, clean_runs: bool) -> str:
    """Prereg §7 attribution outcome."""
    if usd_wall and sol_wall and not clean_runs:
        return "not_separable"
    if usd_wall and sol_wall:
        return "both"
    if usd_wall:
        return "usd_only"
    if sol_wall:
        return "sol_only"
    return "neither"


def bound_line(ci: tuple[float, float], where: str = "$1M") -> str:
    """v1.4 A8: a reading of the pre-registered 95% interval (lo floored, hi ceiled to 2 decimals)."""
    lo, hi = ci
    lo_s, hi_s = f"{math.floor(lo * 100 + 1e-9) / 100:.2f}", f"{math.ceil(hi * 100 - 1e-9) / 100:.2f}"
    if hi < 1:
        return f"At {where}, the 95% interval ({lo_s}–{hi_s}×) rules out any wall."
    if lo > 1:
        return f"At {where}, the 95% interval puts the wall between {lo_s}× and {hi_s}×."
    return (f"At {where}, the data rule out a wall larger than {hi_s}× and a reverse effect below {lo_s}× "
            f"(95% interval).")


def make_headline(verdict: str, W: float, ci: tuple[float, float], n_per_side: int,
                  attribution_outcome: str | None = None, pooled: bool = False, where: str = "$1M") -> Headline:
    """Mechanical headline + the v1.4 bound line read from the CI."""
    from dataclasses import replace
    h = _make_headline(verdict, W, ci, n_per_side, attribution_outcome, pooled)
    return replace(h, bound=bound_line(ci, where))


def _make_headline(verdict: str, W: float, ci: tuple[float, float], n_per_side: int,
                   attribution_outcome: str | None = None, pooled: bool = False) -> Headline:
    if verdict not in VERDICTS:
        raise ValueError(f"unknown verdict {verdict!r}")
    if attribution_outcome not in ATTRIBUTIONS:
        raise ValueError(f"unknown attribution {attribution_outcome!r}")
    w, lo, hi = _fmt(W), _fmt(ci[0]), _fmt(ci[1])
    where = "$500k–$10M (pooled)" if pooled else "$1M"
    near = "round levels" if pooled else "$1M"

    # Attribution outcomes take precedence when the primary shows a wall (prereg §7)
    if verdict in ("Wall", "Weak wall") and attribution_outcome == "not_separable":
        return Headline("not_separable", "The $1M Wall",
                        "Wall found, but $1M and 10,000 SOL were the same place",
                        "Tokens peak just below $1M, which in this period was also about 10,000 SOL. "
                        "This cohort cannot tell which number traders anchor on.",
                        f"Tokens peak just below $1M ≈ 10,000 SOL: {w}× the expected rate")
    if verdict in ("Wall", "Weak wall") and attribution_outcome == "sol_only":
        return Headline("sol_only", "The Wall Is at 10,000 SOL",
                        "The wall is at 10,000 SOL, not $1M",
                        f"Tokens peak just below 10,000 SOL more often than the curve predicts; "
                        f"at $1M itself the excess is {w}× (95% CI {lo}–{hi}).",
                        "The wall is at 10,000 SOL, not $1M")
    if verdict in ("Wall", "Weak wall") and attribution_outcome == "both":
        return Headline("both", "The $1M Wall", "Walls at both $1M and 10,000 SOL",
                        f"Tokens are {w}× more likely to peak just below {where} than the curve predicts "
                        f"(95% CI {lo}–{hi}), and a wall shows at 10,000 SOL too.",
                        f"Walls at both: {w}× more peaks just below {where}")
    if verdict in ("Wall", "Weak wall") and attribution_outcome == "neither":
        return Headline("neither", "The $1M Wall Is a Myth", "Not a $1M wall",
                        f"Across the full cohort more tokens peak just below {where} ({w}×, 95% CI {lo}–{hi}), "
                        f"but not where $1M and 10,000 SOL fall apart: the excess is not about the number $1M.",
                        f"Not a $1M wall: the excess ({w}×) vanishes where $1M ≠ 10,000 SOL")
    if verdict == "Wall":
        return Headline("wall", "The $1M Wall", "The $1M wall is real",
                        f"Tokens are {w}× more likely to peak just below {where} than the smooth curve predicts "
                        f"(95% CI {lo}–{hi}).",
                        f"Tokens are {w}× more likely to peak just below {where}")
    if verdict == "Weak wall":
        return Headline("weak_wall", "The $1M Wall", "A small wall at $1M",
                        f"Slightly more tokens peak just below {where} than the curve predicts: {w}× "
                        f"(95% CI {lo}–{hi}). Real, but smaller than the folklore.",
                        f"A small wall: {w}× more peaks just below {where}")
    if verdict == "No meaningful wall (Myth)":
        return Headline("myth", "The $1M Wall Is a Myth", "No wall at $1M",
                        f"Tokens peak just below and just above {near} about as often as the smooth curve predicts: "
                        f"{w}× (95% CI {lo}–{hi}), from {n_per_side:,}+ tokens per side.",
                        f"No wall at {near}: {w}× the expected rate")
    if verdict == "Reverse":
        return Headline("reverse", "The $1M Wall Is a Myth", "No wall — the opposite, if anything",
                        f"Fewer tokens peak just below {where} than the curve predicts: {w}× (95% CI {lo}–{hi}). "
                        f"Prices tend to push through {near}, not stop under it.",
                        f"No wall: fewer peaks just below {where} ({w}×)")
    return Headline("not_enough", "The $1M Wall", "Not enough tokens to tell",
                    f"About {n_per_side:,} tokens per side reached {near} in this cohort: the estimate is {w}× "
                    f"(95% CI {lo}–{hi}), too uncertain to call a wall or a myth.",
                    f"Not enough tokens to tell: {w}× (CI {lo}–{hi})")


ALL_CASES = [  # (verdict, attribution) combinations the app can show; used by tests
    ("Wall", "usd_only"), ("Wall", "both"), ("Wall", "sol_only"), ("Wall", "not_separable"), ("Wall", "neither"),
    ("Weak wall", "usd_only"), ("Weak wall", "not_separable"),
    ("No meaningful wall (Myth)", "neither"), ("Reverse", "neither"), ("Not enough tokens to tell", None),
]
