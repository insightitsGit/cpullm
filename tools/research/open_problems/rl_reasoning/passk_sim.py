"""Discovery #6 — does RL expand reasoning beyond the base model, or only sharpen it?

Minimal, exactly-computable model of pass@k. The base model has a latent per-problem single-sample
success probability p_i (a fraction of problems are OUTSIDE its reach, p_i = 0 — the "reasoning
boundary"). RL acts through two composable operators with one knob each:

  * sharpening (beta):   s_i = p_i ** (1/(1+beta)) on reachable problems  -> raises pass@1, AND
                         collapses sampling diversity to a finite ceiling of D distinct solutions:
                         k_eff(k) = D * (1 - (1 - 1/D)**k)   (k_eff = 1 at k=1, saturates at D).
                         A finite D caps RL coverage on a problem at 1-(1-s)**D < 1, while the base
                         (independent tries, no ceiling) climbs to 1 -- so the base OVERTAKES RL at
                         high k on the shared support. Lower D = stronger entropy/diversity collapse.
  * expansion (eps):     a fraction eps of the base-unreachable problems (p_i = 0) acquire a small
                         p>0 that RL can reach (genuine new capability); the base still scores 0 there.

pass@k for a problem with success prob s over k_eff independent tries = 1 - (1-s)**k_eff.
Aggregate pass@k (a.k.a. coverage) = mean over all N problems.

Claim under test (reconciliation): with eps = 0 the base MATCHES/EXCEEDS the RL model at every k>=2
(RL wins only at pass@1) — the Yue "sharpening" result; with eps > 0 the RL model's HIGH-k asymptote
exceeds the base — the ProRL "expansion" result. The governing variable is exploration reach eps
relative to the diversity cost rho, and the diagnostic is the large-k asymptotic gap, not any single
mid-range pass@k (which can sit in a diversity-cost dip).

UNVERIFIED_HYPOTHESIS. Not a claim about any specific deployed model.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "rl_reasoning"
OUT.mkdir(parents=True, exist_ok=True)

N = 4000                 # problems
Q0 = 0.5                 # fraction reachable by the base model (p_i > 0); rest are p_i = 0
BETA = 3.0               # sharpening strength (raises pass@1 on reachable problems)
A, B = 0.5, 4.0          # Beta(a,b) for base reachable success probs (skewed low: hard but reachable)
KGRID = np.unique(np.round(np.logspace(0, 20, 90, base=2)).astype(int))                  # k = 1 .. ~1e6
SEEDS = 40


def base_probs(seed):
    rng = np.random.default_rng(seed)
    p = np.zeros(N)
    n_reach = int(round(Q0 * N))
    p[:n_reach] = rng.beta(A, B, n_reach)         # reachable problems
    # the remaining N - n_reach have p = 0 (outside the base reasoning boundary)
    return p, n_reach


def passk_curve(s, k_eff_fn, kgrid):
    """Aggregate pass@k over all problems. s: array of per-problem single-sample success probs.
    k_eff_fn: maps k -> effective independent tries."""
    s = np.clip(s, 0.0, 1.0)
    out = np.empty(len(kgrid))
    for j, k in enumerate(kgrid):
        keff = k_eff_fn(k)
        out[j] = np.mean(1.0 - (1.0 - s) ** keff)
    return out


def run_cell(eps, D, beta, seed):
    p, n_reach = base_probs(seed)
    rng = np.random.default_rng(seed * 7919 + 1)
    # --- base model: independent tries on its reachable support ---
    base = passk_curve(p, lambda k: k, KGRID)
    # --- RL model ---
    s_rl = p.copy()
    reach = p > 0
    s_rl[reach] = p[reach] ** (1.0 / (1.0 + beta))         # sharpening -> higher pass@1
    # expansion: a fraction eps of the unreachable problems become reachable for RL
    unreach_idx = np.where(p == 0)[0]
    n_new = int(round(eps * len(unreach_idx)))
    if n_new > 0:
        new = rng.choice(unreach_idx, n_new, replace=False)
        p_new = rng.beta(A, B, n_new)                      # new problems are base-like in difficulty
        s_rl[new] = p_new ** (1.0 / (1.0 + beta))          # RL reaches them (with the same sharpening)
    keff = lambda k: D * (1.0 - (1.0 - 1.0 / D) ** k)      # diversity ceiling: effective tries -> D
    rl = passk_curve(s_rl, keff, KGRID)
    # analytic k->inf asymptotes: base reaches 1 on every reachable problem (coverage = fraction p>0);
    # RL is capped at 1-(1-s)^D on each problem it can touch.
    base_asym = float(np.mean(p > 0))
    rl_asym = float(np.mean(1.0 - (1.0 - s_rl) ** D))
    return base, rl, base_asym, rl_asym


def crossover_struct(base, rl, base_asym, rl_asym, kgrid):
    """Describe the RL-minus-base gap over k: pass@1 gap, worst dip, the TRUE k->inf asymptotic gap
    (analytic), the finite-budget crossover location, and the regime (by the true asymptote)."""
    gap = rl - base
    iK = len(kgrid) - 1
    dip_i = int(np.argmin(gap))
    base_ahead = gap < -1e-9
    crosses_finite = bool(base_ahead[1:].any())            # base exceeds RL at some k in the grid
    # first k where base overtakes RL (the crossover budget), else None
    kstar = None
    for j in range(1, len(kgrid)):
        if base_ahead[j]:
            kstar = int(kgrid[j]); break
    asym_gap = rl_asym - base_asym                         # true k->inf gap (the diagnostic)
    regime = "expansion" if asym_gap > 1e-3 else ("sharpening" if asym_gap < -1e-3 else "neutral")
    return dict(
        pass1_gap=float(gap[0]),
        min_gap=float(gap[dip_i]), min_gap_k=int(kgrid[dip_i]),
        asym_gap=float(asym_gap), base_asym=float(base_asym), rl_asym=float(rl_asym),
        crosses=crosses_finite, kstar=(kstar if kstar is not None else -1), regime=regime,
    )


def main():
    t0 = time.time()
    EPS = [0.0, 0.01, 0.03, 0.1, 0.3]
    DIV = [4, 16, 64]       # effective diversity ceiling (max distinct solutions); lower = more collapse
    res = {"meta": dict(N=N, Q0=Q0, BETA=BETA, A=A, B=B, kgrid=KGRID.tolist(),
                        seeds=SEEDS, eps=EPS, div=DIV), "cells": {}, "curves": {}}
    for eps in EPS:
        for D in DIV:
            bs, rs, structs = [], [], []
            for s in range(SEEDS):
                base, rl, ba, ra = run_cell(eps, D, BETA, s)
                bs.append(base); rs.append(rl)
                structs.append(crossover_struct(base, rl, ba, ra, KGRID))
            bs = np.array(bs); rs = np.array(rs)
            key = f"eps={eps}|D={D}"
            # aggregate struct via bootstrap over seeds
            def agg(field):
                v = np.array([st[field] for st in structs], float)
                return dict(mean=float(v.mean()),
                            lo=float(np.percentile(v, 2.5)), hi=float(np.percentile(v, 97.5)))
            regimes = [st["regime"] for st in structs]
            kstars = [st["kstar"] for st in structs if st["kstar"] > 0]
            res["cells"][key] = dict(
                pass1_gap=agg("pass1_gap"), min_gap=agg("min_gap"),
                asym_gap=agg("asym_gap"), base_asym=agg("base_asym"), rl_asym=agg("rl_asym"),
                frac_crosses=float(np.mean([st["crosses"] for st in structs])),
                kstar_median=(float(np.median(kstars)) if kstars else -1.0),
                regime=max(set(regimes), key=regimes.count),
            )
            res["curves"][key] = dict(base=bs.mean(0).tolist(), rl=rs.mean(0).tolist(),
                                      base_sd=bs.std(0).tolist(), rl_sd=rs.std(0).tolist())
            c = res["cells"][key]
            print(f"{key:<16} regime={c['regime']:<10} pass1 {c['pass1_gap']['mean']:+.3f}  "
                  f"dip {c['min_gap']['mean']:+.3f}  asym(k→∞) {c['asym_gap']['mean']:+.3f}  "
                  f"crosses {c['frac_crosses']:.2f}  k*≈{c['kstar_median']:.0f}")
        (OUT / "PASSK.json").write_text(json.dumps(res))
    res["runtime_s"] = time.time() - t0
    (OUT / "PASSK.json").write_text(json.dumps(res))
    print(f"done in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
