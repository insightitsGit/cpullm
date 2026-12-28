#!/usr/bin/env python3
"""Discovery #14 HARDENING: stress-test "the scaling relation + shape collapse discriminate criticality from
non-critical power-law mimics".

H1 subsampling control (Priesemann): observe only a fraction p of events (binomial thinning) of the CRITICAL
   process. Does the battery survive subsampling, or does subsampling make a critical system fail / a mimic pass?
H2 second mimic with IDENTICAL MARGINALS: bootstrap S and T independently from the critical process's own
   empirical size/duration distributions (so tau, alpha match A exactly) with random profiles. If the battery
   works, this decisive control -- same marginals, destroyed coupling -- must fail the scaling relation.
H3 finite-size robustness: does the critical-vs-mimic separation (scaling mismatch, shape residual) persist as
   the number of avalanches N shrinks?
"""
import os, sys, json
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from cb_sim import branching_avalanches, stochastic_mimic, analyze

OUT = "/home/user/cpullm/output/open_problems/critical_brain"


def subsample(profiles, p, rng):
    """Binomial thinning: observe each event with prob p. Returns new S, T, profiles (drop empty)."""
    S, T, P = [], [], []
    for prof in profiles:
        obs = rng.binomial(prof.astype(int), p).astype(float)
        if obs.sum() <= 0:
            continue
        # trim leading/trailing empty time steps (unobserved onset/offset)
        nz = np.nonzero(obs)[0]
        obs = obs[nz[0]:nz[-1] + 1]
        S.append(float(obs.sum())); T.append(len(obs)); P.append(obs)
    return np.array(S), np.array(T), P


def matched_marginal_mimic(S, T, rng):
    """Bootstrap S and T INDEPENDENTLY from the given empirical marginals (identical tau/alpha, no coupling)."""
    Sb = rng.choice(S, size=len(S), replace=True)
    Tb = rng.choice(T, size=len(T), replace=True).astype(int)
    Tb = np.maximum(Tb, 1)
    profiles = []
    for s, t in zip(Sb, Tb):
        if t == 1:
            profiles.append(np.array([float(s)])); continue
        cuts = np.sort(rng.integers(0, max(int(s), 1), size=t - 1))
        seg = np.diff(np.concatenate([[0], cuts, [int(s)]])).astype(float) + 1.0
        profiles.append(seg)
    return Sb.astype(float), Tb.astype(float), profiles


def main():
    rng = np.random.default_rng(1)
    N = 200000
    print("generating base critical + mimic ...")
    Sa, Ta, Pa = branching_avalanches(1.0, N, rng)
    Sc, Tc, Pc = stochastic_mimic(N, rng)

    out = {}

    # ---- H1 subsampling the critical process ----
    h1 = []
    base = analyze("critical_full", Sa, Ta, Pa)
    h1.append(dict(p=1.0, **{k: base[k] for k in ("tau", "alpha", "gamma_measured", "gamma_predicted", "dgamma", "shape_residual")}))
    for p in [0.5, 0.2, 0.1, 0.05]:
        Ss, Ts, Ps = subsample(Pa, p, rng)
        a = analyze(f"sub_{p}", Ss, Ts, Ps)
        h1.append(dict(p=p, **{k: a[k] for k in ("tau", "alpha", "gamma_measured", "gamma_predicted", "dgamma", "shape_residual")}))
        print(f"  subsample p={p}: tau={a['tau']:.2f} g_meas={a['gamma_measured']:.2f} "
              f"g_pred={a['gamma_predicted']:.2f} dgamma={a['dgamma']:.2f} shapeRes={a['shape_residual']:.3f}")
    out["H1"] = h1

    # ---- H2 matched-marginal mimic ----
    Sm, Tm, Pm = matched_marginal_mimic(Sa, Ta, rng)
    crit = analyze("critical", Sa, Ta, Pa)
    mm = analyze("matched_mimic", Sm, Tm, Pm)
    out["H2"] = dict(critical={k: crit[k] for k in ("tau", "alpha", "gamma_measured", "gamma_predicted", "dgamma", "shape_residual")},
                     matched_mimic={k: mm[k] for k in ("tau", "alpha", "gamma_measured", "gamma_predicted", "dgamma", "shape_residual")})
    print(f"\n  H2 critical:      tau={crit['tau']:.2f} alpha={crit['alpha']:.2f} dgamma={crit['dgamma']:.2f} shapeRes={crit['shape_residual']:.3f}")
    print(f"  H2 matched-mimic: tau={mm['tau']:.2f} alpha={mm['alpha']:.2f} dgamma={mm['dgamma']:.2f} shapeRes={mm['shape_residual']:.3f}")

    # ---- H3 finite-size robustness ----
    h3 = []
    for n in [5000, 20000, 50000, 200000]:
        ca = analyze("c", Sa[:n], Ta[:n], Pa[:n])
        cm = analyze("m", Sc[:n], Tc[:n], Pc[:n])
        h3.append(dict(n=n, crit_dgamma=ca["dgamma"], mimic_dgamma=cm["dgamma"],
                       crit_shape=ca["shape_residual"], mimic_shape=cm["shape_residual"]))
        print(f"  N={n:>7}: critical dgamma={ca['dgamma']:.2f} / mimic dgamma={cm['dgamma']:.2f}  "
              f"(sep {cm['dgamma'] - ca['dgamma']:+.2f})")
    out["H3"] = h3

    out["summary"] = dict(
        H1_subsample_breaks=bool(any(h["dgamma"] > 0.4 for h in h1 if h["p"] <= 0.2)),
        H2_mimic_caught=bool(mm["dgamma"] > 0.4 and crit["dgamma"] < 0.3),
        H3_separation_persists=bool(all(h["mimic_dgamma"] - h["crit_dgamma"] > 0.3 for h in h3)))
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "CB_HARDEN.json"), "w"), indent=2, default=float)
    print("\nsummary:", json.dumps(out["summary"], indent=2))
    print("wrote", os.path.join(OUT, "CB_HARDEN.json"))


if __name__ == "__main__":
    main()
