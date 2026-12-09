"""Headline text is chosen mechanically from the pre-registered verdict; every version is tested."""
import numpy as np
import pytest

from rnw import estimator as est, headline as hl, results

EXPECT = {("Wall", "usd_only"): "wall", ("Wall", "both"): "both", ("Wall", "sol_only"): "sol_only",
          ("Wall", "not_separable"): "not_separable", ("Wall", "neither"): "neither",
          ("Weak wall", "usd_only"): "weak_wall", ("Weak wall", "not_separable"): "not_separable",
          ("No meaningful wall (Myth)", "neither"): "myth", ("Reverse", "neither"): "reverse",
          ("Not enough tokens to tell", None): "not_enough"}


@pytest.mark.parametrize("verdict,attr", hl.ALL_CASES)
def test_every_case_has_complete_text(verdict, attr):
    h = hl.make_headline(verdict, 1.234, (1.05, 1.41), 812, attr)
    assert h.key == EXPECT[(verdict, attr)]
    for field in (h.title, h.kicker, h.sentence, h.chart_title):
        assert field and "{" not in field and "None" not in field
    if h.key in ("myth", "reverse", "neither"):
        assert h.title == "The $1M Wall Is a Myth"
    if h.key in ("wall", "weak_wall", "myth", "reverse", "not_enough", "both", "neither"):
        assert "1.23" in h.sentence and "1.05" in h.sentence and "1.41" in h.sentence


def test_unknown_inputs_raise():
    with pytest.raises(ValueError):
        hl.make_headline("Huge wall", 2, (1, 3), 500)
    with pytest.raises(ValueError):
        hl.make_headline("Wall", 2, (1, 3), 500, "maybe")


@pytest.mark.parametrize("usd,sol,clean,out", [(True, False, True, "usd_only"), (False, True, True, "sol_only"),
                                                (True, True, True, "both"), (True, True, False, "not_separable"),
                                                (False, False, True, "neither")])
def test_attribution(usd, sol, clean, out):
    assert hl.attribution(usd, sol, clean) == out


def test_pooled_wording():
    h = hl.make_headline("Wall", 1.5, (1.2, 1.8), 150, "usd_only", pooled=True)
    assert "pooled" in h.sentence


# ---- end to end on synthetic tokens: the verdict -> headline chain ----
def _synth(q, n, seed=3, sol_range=(54, 124)):
    rng = np.random.default_rng(seed)
    x = np.log(250_000) + rng.exponential(1.0, n)
    lnT = np.log(1e6)
    above = np.flatnonzero((x >= lnT) & (x < lnT + 0.10))
    if q > 0:
        mv = above[rng.random(len(above)) < q]
        x[mv] = lnT - 0.10 * rng.random(len(mv))
    elif q < 0:   # reverse: move just-below to just-above
        below = np.flatnonzero((x >= lnT - 0.10) & (x < lnT))
        mv = below[rng.random(len(below)) < -q]
        x[mv] = lnT + 0.10 * rng.random(len(mv))
    sol = rng.uniform(*sol_range, n)
    return x, x - np.log(sol), sol, rng.integers(0, 92, n)


@pytest.mark.parametrize("q,n,keys", [(0.35, 60_000, {"wall", "both", "not_separable"}),
                                      (0.0, 150_000, {"myth", "not_enough"}),
                                      (-0.4, 60_000, {"reverse"}),
                                      (0.0, 3_000, {"not_enough", "myth"})])
def test_build_chooses_headline_mechanically(q, n, keys):
    x, xs, sol, d = _synth(q, n)
    r = results.build(x, xs, sol, d, {"synthetic": True}, B=60, B_placebo=30)
    assert r["headline"]["key"] in keys, (r["primary"]["verdict"], r["primary"]["W"], r["sol"]["attribution"])
    lead = r["pooled"] if r["lead"] == "pooled" else r["primary"]
    assert lead["verdict"] in hl.VERDICTS


def test_low_n_leads_with_pooled():
    x, xs, sol, d = _synth(0.0, 3_000)
    r = results.build(x, xs, sol, d, {"synthetic": True}, B=40, B_placebo=20)
    assert r["primary"]["n_min_side"] < 200 and r["lead"] == "pooled" and r["pooled"]["thresholds"]
