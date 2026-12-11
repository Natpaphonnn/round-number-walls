"""Builds the aggregates file the app reads (results/aggregates.json). Same code for synthetic and real data.
Only derived aggregates go in it: counts per bin, fitted curves, ratios, CIs. No per-token prices."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import config, estimator as est, headline as hl, robustness as rb

from .aggregates import RESULTS_DIR, SYNTH_DIR  # noqa: E402
CHART1_RANGE = (300_000.0, 3_000_000.0)


def git_tag_hashes(tags=("prereg-v1", "prereg-v1.1", "prereg-v1.2", "prereg-v1.3", "prereg-v1.4")) -> dict:
    out = {}
    for t in tags:
        r = subprocess.run(["git", "rev-list", "-n", "1", t], capture_output=True, text=True, cwd=config.ROOT)
        out[t] = r.stdout.strip()[:7] if r.returncode == 0 else None
    return out


def bootstrap_fits(x, clusters, T, spec, B, seed):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    members = [np.flatnonzero(inv == k) for k in range(len(uniq))]
    W, cfs = np.full(B, np.nan), []
    for b in range(B):
        idx = np.concatenate([members[k] for k in rng.integers(0, len(uniq), len(uniq))])
        try:
            f = est.fit_threshold(x[idx], T, spec)
            W[b] = f.W
            cfs.append(f.cf)
        except Exception:
            cfs.append(None)
    return W, cfs


def threshold_result(x, clusters, T, B, seed, spec=est.Spec(), keep_curve=False):
    fit = est.fit_threshold(x, T, spec)
    W, cfs = bootstrap_fits(x, clusters, T, spec, B, seed)
    lo, hi, p = est.ci_and_p(fit.W, W)
    ok = np.isfinite(W) & (W > 0)
    se = float(np.std(np.log(W[ok]), ddof=1))
    r = {"T": T, "W": fit.W, "ci": [lo, hi], "p": p, "raw_ratio": fit.raw_ratio, "n_below": fit.n_below,
         "n_above": fit.n_above, "n_min_side": min(fit.n_below, fit.n_above), "b": fit.b, "m": fit.m,
         "se_logW": se, "z": float(np.log(fit.W) / se) if fit.W > 0 else None, "bootstrap": est.draw_failures(W),
         "pass_through": est.pass_through_prereg(x, T)}
    if keep_curve:
        good = np.array([c for c in cfs if c is not None])
        r["curve"] = {"edges": fit.edges.tolist(), "obs": fit.obs.tolist(), "cf": fit.cf.tolist(),
                      "cf_lo": np.quantile(good, 0.025, axis=0).tolist(), "cf_hi": np.quantile(good, 0.975, axis=0).tolist(),
                      "own": fit.own.tolist()}
        r["pass_through"]["cf_rate"] = est.pass_through_cf(fit, x)["counterfactual"]
    return r, fit


def pooled_result(x, clusters, B, seed, spec=est.Spec()):
    """Prereg §6.2 low-n lead: stacked estimator over $500k/$1M/$5M/$10M, token-level cluster bootstrap."""
    Ts = (est.PRIMARY_T,) + tuple(est.FAMILY_T)
    stat = lambda idx: est.fit_pooled({T: x[idx] for T in Ts}, spec).W   # noqa: E731
    fit = est.fit_pooled({T: x for T in Ts}, spec)
    draws = est.cluster_bootstrap(lambda idx: _safe(stat, idx), len(x), clusters, B=B, seed=seed)
    lo, hi, p = est.ci_and_p(fit.W, draws)
    return {"W": fit.W, "ci": [lo, hi], "p": p, "n_below": fit.n_below, "n_above": fit.n_above,
            "n_min_side": min(fit.n_below, fit.n_above), "thresholds": list(Ts), "bootstrap": est.draw_failures(draws),
            "verdict": est.verdict(fit.W, (lo, hi), min(fit.n_below, fit.n_above), None)}


def _safe(f, idx):
    try:
        return f(idx)
    except Exception:
        return np.nan


def chart1_bins(x, lnT=np.log(est.PRIMARY_T), bw=0.05, rng=CHART1_RANGE):
    n_lo = int(np.floor((np.log(rng[0]) - lnT) / bw)); n_hi = int(np.ceil((np.log(rng[1]) - lnT) / bw))
    edges = lnT + bw * np.arange(n_lo, n_hi + 1)
    obs, _ = np.histogram(x, bins=edges)
    return {"edges_usd": np.exp(edges).tolist(), "obs": obs.tolist()}


def build(x_usd, x_sol, sol_at_peak, clusters, meta: dict, B=2000, B_placebo=None, seed=est.SEED,
          tokens=None, B_robust=None, B_scan=None) -> dict:
    """x_usd/x_sol: ln peak market cap per eligible token; sol_at_peak: SOLUSD at the peak hour.
    tokens: the fine-pulled token table (peak_record columns) for §9 robustness, §5.6 tiers, §5.7 density test,
    named supply checks and the descriptive level scan (prereg v1.4)."""
    B_placebo = B_placebo or B
    x_usd, x_sol, sol_at_peak, clusters = map(np.asarray, (x_usd, x_sol, sol_at_peak, clusters))
    prim, prim_fit = threshold_result(x_usd, clusters, est.PRIMARY_T, B, seed, keep_curve=True)
    fam = {}
    for T in est.FAMILY_T:
        try:
            fam[T], _ = threshold_result(x_usd, clusters, T, B, seed)
        except Exception as e:
            fam[T] = {"T": T, "error": str(e)[:120]}
    holm = est.holm({T: r["p"] for T, r in fam.items() if "p" in r})
    for T, r in fam.items():
        if T in holm:
            r["p_holm"] = holm[T]
            r["verdict"] = est.verdict(r["W"], tuple(r["ci"]), r["n_min_side"], None)
    floor = max(est.FINE_SCREEN_USD, est.GRAD_FLOOR_SOL * float(np.max(sol_at_peak)))
    plc = []
    for P in est.placebo_grid(data_floor_usd=floor):
        try:
            r, _ = threshold_result(x_usd, clusters, float(P), B_placebo, seed)
            r["counted"] = r["n_min_side"] >= 100
            plc.append(r)
        except Exception as e:
            plc.append({"T": float(P), "error": str(e)[:120], "counted": False})
    zs = [r["z"] for r in plc if r.get("counted") and r.get("z") is not None]
    z_rank = 1 + sum(z > prim["z"] for z in zs)
    prim["z_rank"], prim["n_placebos_counted"] = z_rank, len(zs)
    prim["verdict"] = est.verdict(prim["W"], tuple(prim["ci"]), prim["n_min_side"], z_rank)
    # SOL space (prereg §7)
    sol, _ = threshold_result(x_sol, clusters, est.SOL_SECONDARY_T, B, seed)
    sol["verdict"] = est.verdict(sol["W"], tuple(sol["ci"]), sol["n_min_side"], None)
    try:
        fee, _ = threshold_result(x_sol, clusters, est.SOL_FEE_TEST_T, B, seed)
    except ValueError as e:   # e.g. 14,740 SOL: 10k/20k/25k SOL windows leave too few bins for a cubic
        fee = {"T": est.SOL_FEE_TEST_T, "infeasible": True, "error": str(e)}
    clean = {}
    for lab, (lo_b, hi_b) in (("r3", est.CLEAN_SOL_BOUNDS), ("strict", est.STRICT_SOL_BOUNDS)):
        m = (sol_at_peak < lo_b) | (sol_at_peak > hi_b)
        try:
            cu, _ = threshold_result(x_usd[m], clusters[m], est.PRIMARY_T, B, seed)
            cs, _ = threshold_result(x_sol[m], clusters[m], est.SOL_SECONDARY_T, B, seed)
            runs = min(cu["n_min_side"], cs["n_min_side"]) >= 200
            for c in (cu, cs):
                c["verdict"] = est.verdict(c["W"], tuple(c["ci"]), c["n_min_side"], None)
            clean[lab] = {"usd": cu, "sol": cs, "runs": runs, "n_tokens": int(m.sum())}
        except Exception as e:
            clean[lab] = {"runs": False, "error": str(e)[:120], "n_tokens": int(m.sum())}
    if clean["r3"].get("runs"):
        for k in ("usd", "sol"):
            clean["r3"][k]["verdict_reported"] = est.clean_subsample_verdict(
                clean["r3"][k]["verdict"], clean["strict"].get(k, {}).get("verdict", "Not enough tokens to tell"))
    wall_words = ("Wall", "Weak wall")
    usd_wall = prim["verdict"] in wall_words and (not clean["r3"].get("runs") or clean["r3"]["usd"]["ci"][0] > 1.0)
    sol_wall = sol["verdict"] in wall_words and (not clean["r3"].get("runs") or clean["r3"]["sol"]["ci"][0] > 1.0)
    attr = hl.attribution(usd_wall, sol_wall, bool(clean["r3"].get("runs")))
    pooled = None
    if prim["n_min_side"] < 200:      # prereg §6.2: lead with the pooled estimate; $1M shown in a forest plot
        pooled = pooled_result(x_usd, clusters, B, seed)
        lead = pooled
    else:
        lead = prim
    h = hl.make_headline(lead["verdict"], lead["W"], tuple(lead["ci"]), lead["n_min_side"], attr,
                         pooled=pooled is not None, where="the pooled levels ($500k, $1M, $5M, $10M)" if pooled else "$1M")
    spread = float(np.quantile(sol_at_peak, 0.9) / np.quantile(sol_at_peak, 0.1))
    robust, scan, rsum, checks, supply = None, None, None, None, None
    if tokens is not None:
        assert int(rb.eligible_mask(tokens).sum()) == len(x_usd), "token table and x_usd disagree on eligibility"
        robust = rb.robustness(tokens, B_robust or B, seed)
        # A10: verdict word under each named check; its z is ranked against the primary's counted placebos
        checks = {}
        for name in rb.CHECKS:
            r = robust.get(name, {})
            if "W" in r:
                rank = 1 + sum(z > r["z"] for z in zs)
                r["z_rank"] = rank
                r["verdict"] = est.verdict(r["W"], tuple(r["ci"]), r["n_min_side"], rank)
                checks[name] = {"verdict": r["verdict"], "differs_from_primary": r["verdict"] != prim["verdict"]}
        # A10: fixed closing sentence (runs at $1M only: tiers and the density ratio are other quantities)
        runs = [r for k, r in robust.items() if not k.startswith("tier_")
                and k not in ("density_test_mccrary", "fit_window_pm0.8")     # ±0.8 = primary by construction
                and "W" in r and not r.get("too_few_tokens")]
        k_in = sum(r["ci"][0] <= prim["W"] <= r["ci"][1] for r in runs)
        rsum = {"k": int(k_in), "m": len(runs),
                "sentence": f"{k_in} of {len(runs)} estimable runs have a CI containing the primary W."}
        supply = rb.supply_distribution(tokens)
        levels = {est.PRIMARY_T: prim} | {f["T"]: f for f in fam.values() if "W" in f}   # tiers() applies the guard
        for T in (2_000_000.0, 2_500_000.0, 3_000_000.0):
            r = rb._run(x_usd, clusters, T, B_robust or B, seed)
            if "W" in r:
                levels[T] = r
        for g, r in rb.tiers(levels, plc).items():
            robust[f"tier_{g}"] = r
        scan = rb.level_scan(x_usd, clusters, floor, B_scan or max(500, (B_robust or B) // 4), seed)
    out = {
        "synthetic": bool(meta.get("synthetic", False)),
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prereg_tags": git_tag_hashes(),
        "cohort": meta.get("cohort", {}) | {"n_eligible": int(len(x_usd))},
        "primary": prim, "pooled": pooled, "lead": "pooled" if pooled else "primary", "family": [fam[T] for T in est.FAMILY_T], "placebos": plc,
        "sol": {"secondary_10k": sol, "fee_14740": fee, "clean": clean, "attribution": attr,
                "solusd_p90_over_p10": spread},
        "robustness": robust, "robustness_summary": rsum, "checks": checks, "supply_flagged_distribution": supply,
        "level_scan": scan,
        "headline": h.__dict__, "chart1": chart1_bins(x_usd),
        "endpoints": {
            "chart1": "GET /onchain/networks/solana/pools/{pool}/ohlcv/{day|hour|minute} (CoinGecko) · Solana RPC getTokenSupply",
            "placebos": "same OHLCV-derived peaks as Chart 1",
            "sol": "GET /coins/solana/market_chart/range (hourly SOLUSD, CoinGecko)",
            "live": "GET /onchain/pools/megafilter?networks=solana&dexes=pumpswap&fdv_usd_min=…&fdv_usd_max=…",
            "check": "GET /onchain/networks/solana/tokens/{mint} (CoinGecko) · Solana RPC getTokenSupply",
            "cohort": "Solana RPC getSignaturesForAddress + getTransaction (pump.fun migrate) · CoinGecko trades/range + megafilter (coverage)"},
    }
    return out


def save(res: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    f = directory / "aggregates.json"
    f.write_text(json.dumps(res, indent=1, default=lambda o: float(o) if isinstance(o, np.floating) else int(o)))
    return f


from .aggregates import load  # noqa: E402,F401  (re-export)
