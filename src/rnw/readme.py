"""Fills README.template.md from results/aggregates.json. A value that is missing leaves its {{RESULT_x}}
placeholder in place, and tests/test_readme.py fails while any placeholder remains in README.md."""
from __future__ import annotations

import re

from . import display

PLACEHOLDER = re.compile(r"\{\{RESULT_[A-Z0-9_]+\}\}")
ATTR_TEXT = {
    "usd_only": "The wall is in dollars: it holds where $1M and 10,000 SOL fall apart, and 10,000 SOL shows no wall.",
    "sol_only": "The wall is at 10,000 SOL, not $1M.",
    "both": "Walls show at both $1M and 10,000 SOL, including where the two fall apart.",
    "neither": None,      # shown as the labelled §7 quote (display.attribution_box); see prereg deviations, 11 Dec
    "not_separable": "Not separable: in this period $1M and 10,000 SOL were too close to tell apart.",
}


def _ci(r):
    return f"{r['ci'][0]:.2f}–{r['ci'][1]:.2f}"


def values(R: dict, live_url: str | None = None) -> dict:
    P, lead = R["primary"], (R.get("pooled") if R.get("lead") == "pooled" else R["primary"])
    c, tags = R.get("cohort", {}), R.get("prereg_tags", {})
    fam = "; ".join(f"${f['T']/1e6:g}M → " .replace("$0.5M", "$500k") + (f"W = {f['W']:.2f} ({_ci(f)}), {f.get('verdict', '')}"
                    if "W" in f else "not estimable") for f in R.get("family", []))
    pt = P.get("pass_through", {})
    cov = c.get("coverage_text")
    v = {
        "HEADLINE_SENTENCE": R["headline"]["sentence"],
        "BOUND": R["headline"].get("bound"),
        "CHART_TITLE": display.chart_title(R),
        "H1": display.H1,
        "DECK": display.deck(R) if R.get("primary", {}).get("pass_through") else None,
        "VERDICT": lead.get("verdict") + (" (pooled estimate, pre-registered low-n lead)" if lead is not P else ""),
        "W": f"{P['W']:.2f}", "CI": _ci(P),
        "N_TOKENS": f"{c['n_eligible']:,}" if "n_eligible" in c else None,
        "N_PER_SIDE": f"{P['n_min_side']:,}",
        "ZRANK": str(P.get("z_rank")) if P.get("z_rank") else None,
        "N_PLACEBOS": str(P["n_placebos_counted"] + 1) if "n_placebos_counted" in P else None,
        "FAMILY": fam or None,
        "SOL_ATTRIBUTION": ATTR_TEXT.get(R.get("sol", {}).get("attribution")) or display.attribution_box(R),
        "ATTRIBUTION_BOX": display.attribution_box(R) or "",
        "LIMITS": "\n".join(f"- {x}" for x in display.limits(R)) if R.get("robustness") else None,
        "PASS_THROUGH": f"{pt['rate']:.1%} (95% CI {pt['lo']:.1%}–{pt['hi']:.1%}; {pt['k']:,} of {pt['n']:,})" if pt else None,
        "COVERAGE": cov,
        "COHORT_SOURCE": c.get("source"),
        "SNAPSHOT": c.get("snapshot_utc"),
        "CALLS": f"{c['cg_calls']:,}" if c.get("cg_calls") else None,
        "PREREG_V1": tags.get("prereg-v1"), "PREREG_V11": tags.get("prereg-v1.1"), "PREREG_V12": tags.get("prereg-v1.2"), "PREREG_V13": tags.get("prereg-v1.3"), "PREREG_V14": tags.get("prereg-v1.4"),
        "LIVE_URL": live_url,
    }
    return {k: x for k, x in v.items() if x not in (None, "")}


def render(template: str, vals: dict) -> str:
    return PLACEHOLDER.sub(lambda m: str(vals.get(m.group(0)[9:-2], m.group(0))), template)


def remaining(text: str) -> list[str]:
    return sorted(set(PLACEHOLDER.findall(text)))
