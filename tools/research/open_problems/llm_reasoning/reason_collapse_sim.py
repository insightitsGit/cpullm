#!/usr/bin/env python3
"""Discovery #7 — Is LLM reasoning genuine or pattern-matching?

A minimal, simulable model that reconciles the 'Illusion of Thinking' debate.
A reasoning model solving problems of complexity n (number of steps) is a MIXTURE of
two pure mechanisms, with executor weight w:

  * Pattern-matcher (PM): succeeds iff the instance is within the memorised template
    support -> accuracy cliff at the training-distribution boundary n_tr.
      - BUDGET-INVARIANT (does not depend on output budget L)
      - FRAGILE to surface perturbation delta: a_PM *= exp(-lam_PM * delta)
  * Budget-limited executor (EX): runs n steps each correct w.p. (1-eps), and the answer
    needs output length proportional to n, capped at budget L.
      - accuracy = (1-eps)^n * 1[n <= L]  -> cliff at min(error-horizon, budget L)
      - the cliff MOVES with budget L
      - INVARIANT to surface perturbation

Both mechanisms produce an accuracy collapse at high complexity. The claim 'collapse =>
no real reasoning' is therefore under-identified. The decisive, measurable diagnostics:

  (1) budget-elasticity of the collapse threshold  E_L = d n*/d L   (PM->0, EX->1)
  (2) perturbation-sensitivity                      S_d              (PM large, EX->0)

which place any model/task on a 2D plane, and the 'budget-rescue' experiment: the fraction
of a collapse recovered by doubling the output budget measures the executor weight w.

Outputs output/open_problems/llm_reasoning/SIM.json. CPU-only, < 1 min.
"""
import json, os
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/llm_reasoning"
os.makedirs(OUT, exist_ok=True)

# ---- model parameters -------------------------------------------------------
N_MAX   = 40            # max problem complexity (steps)
N_GRID  = np.arange(1, N_MAX + 1)
N_TR    = 12            # pattern-matcher training-distribution boundary
W_TR    = 1.2           # softness of the PM template cliff
EPS     = 0.03          # executor per-step error  -> error-horizon ln2/eps ~ 23 steps
LAM_PM  = 2.0           # PM surface-perturbation decay rate
M       = 2000          # instances per (complexity, condition)
SEEDS   = 30

def a_pm(n, delta=0.0):
    """Pattern-matcher success probability at complexity n, perturbation delta."""
    base = 1.0 / (1.0 + np.exp((n - N_TR) / W_TR))
    return base * np.exp(-LAM_PM * delta)

def a_ex(n, L, delta=0.0):
    """Budget-limited executor success probability (perturbation-invariant)."""
    return np.where(n <= L, (1.0 - EPS) ** n, 0.0)

def sim_accuracy(n, L, w, delta, rng):
    """Monte-Carlo measured accuracy over M instances of complexity n.
    Each instance is an executor w.p. w, else a pattern-matcher."""
    is_ex = rng.random(M) < w
    out = np.empty(M)
    # executor instances: n Bernoulli steps must all succeed, and n must fit budget L
    nex = int(is_ex.sum())
    if nex:
        if n > L:
            out[is_ex] = 0.0
        else:
            steps_ok = (rng.random((nex, n)) < (1.0 - EPS)).all(axis=1)
            out[is_ex] = steps_ok.astype(float)
    # pattern-matcher instances
    npm = M - nex
    if npm:
        out[~is_ex] = (rng.random(npm) < a_pm(n, delta)).astype(float)
    return out.mean()

def collapse_threshold(acc_curve, ns):
    """Complexity at which accuracy crosses 0.5 (linear interpolation)."""
    acc = np.asarray(acc_curve)
    below = np.where(acc < 0.5)[0]
    if len(below) == 0:
        return float(ns[-1])            # never collapses in range
    i = below[0]
    if i == 0:
        return float(ns[0])
    x0, x1 = ns[i - 1], ns[i]
    y0, y1 = acc[i - 1], acc[i]
    if y0 == y1:
        return float(x1)
    return float(x0 + (0.5 - y0) * (x1 - x0) / (y1 - y0))

# ---- Panel A: accuracy-vs-complexity curves (the collapse moves for EX) ------
print("Panel A: collapse curves ...")
curves = {}
configs = [
    ("PM (pattern-matcher)",        1e9, 0.0),   # w handled below; L irrelevant
    ("EX budget L=16",              16,  1.0),
    ("EX budget L=28",              28,  1.0),
    ("EX unbudgeted",               1e9, 1.0),
    ("mixture w=0.5, L=16",         16,  0.5),
]
rng = np.random.default_rng(0)
for label, L, w in configs:
    seed_curves = []
    for s in range(SEEDS):
        r = np.random.default_rng(1000 + s)
        seed_curves.append([sim_accuracy(int(n), L, w, 0.0, r) for n in N_GRID])
    arr = np.array(seed_curves)                 # (SEEDS, N_MAX)
    curves[label] = {
        "n": N_GRID.tolist(),
        "mean": arr.mean(0).tolist(),
        "lo": np.percentile(arr, 2.5, axis=0).tolist(),
        "hi": np.percentile(arr, 97.5, axis=0).tolist(),
        "nstar": float(np.mean([collapse_threshold(c, N_GRID) for c in arr])),
    }

# ---- Panel B: the 2D diagnostic plane ---------------------------------------
# For each executor weight w: budget-elasticity E_L = d n*/d L  (slope over budget-limited
# range), and perturbation-sensitivity S_d = -(acc(delta=1)-acc(delta=0)) at mid complexity.
print("Panel B: 2D diagnostic plane ...")
W_GRID   = np.linspace(0.0, 1.0, 11)
L_SWEEP  = np.array([8, 12, 16, 20])          # budget-limited range (< error-horizon ~23)
N_MID    = 8                                   # a complexity where both mechanisms are alive
plane = {"w": [], "elasticity": [], "elasticity_lo": [], "elasticity_hi": [],
         "pert_sens": [], "pert_sens_lo": [], "pert_sens_hi": []}
for w in W_GRID:
    el_seeds, ps_seeds = [], []
    for s in range(SEEDS):
        r = np.random.default_rng(5000 + s)
        # elasticity: n* as a function of budget L, slope via least squares
        nstars = []
        for L in L_SWEEP:
            curve = [sim_accuracy(int(n), int(L), w, 0.0, r) for n in N_GRID]
            nstars.append(collapse_threshold(curve, N_GRID))
        slope = np.polyfit(L_SWEEP, nstars, 1)[0]
        el_seeds.append(slope)
        # perturbation sensitivity at mid complexity
        a0 = sim_accuracy(N_MID, 1000, w, 0.0, r)
        a1 = sim_accuracy(N_MID, 1000, w, 1.0, r)
        ps_seeds.append(a0 - a1)
    plane["w"].append(float(w))
    plane["elasticity"].append(float(np.mean(el_seeds)))
    plane["elasticity_lo"].append(float(np.percentile(el_seeds, 2.5)))
    plane["elasticity_hi"].append(float(np.percentile(el_seeds, 97.5)))
    plane["pert_sens"].append(float(np.mean(ps_seeds)))
    plane["pert_sens_lo"].append(float(np.percentile(ps_seeds, 2.5)))
    plane["pert_sens_hi"].append(float(np.percentile(ps_seeds, 97.5)))

# ---- Panel C: the budget-rescue experiment ----------------------------------
# Fraction of the collapsed region recovered by doubling the output budget L1->L2,
# as a function of executor weight w. Prediction: recovered fraction is proportional to w.
print("Panel C: budget-rescue ...")
L1, L2 = 14, 28
rescue = {"w": [], "recovered": [], "lo": [], "hi": []}
for w in W_GRID:
    rec_seeds = []
    for s in range(SEEDS):
        r = np.random.default_rng(9000 + s)
        a1 = np.array([sim_accuracy(int(n), L1, w, 0.0, r) for n in N_GRID])
        a2 = np.array([sim_accuracy(int(n), L2, w, 0.0, r) for n in N_GRID])
        # recovered accuracy mass in the band that L1 could not reach but L2 can
        band = (N_GRID > L1) & (N_GRID <= L2)
        gained = (a2[band] - a1[band]).clip(min=0).sum()
        ceiling = (1.0 - a1[band]).clip(min=0).sum()      # headroom
        rec_seeds.append(gained / ceiling if ceiling > 0 else 0.0)
    rescue["w"].append(float(w))
    rescue["recovered"].append(float(np.mean(rec_seeds)))
    rescue["lo"].append(float(np.percentile(rec_seeds, 2.5)))
    rescue["hi"].append(float(np.percentile(rec_seeds, 97.5)))

# ---- closed-form anchors ----------------------------------------------------
err_horizon = np.log(2) / (-np.log(1 - EPS))
anchors = {
    "error_horizon_steps": float(err_horizon),
    "pm_boundary": float(N_TR),
    "note": "Pure EX in the budget-limited regime (L<error-horizon) has n*=L exactly, so "
            "elasticity dn*/dL=1; pure PM has n*=n_tr, elasticity 0. Perturbation-sensitivity "
            "is lam_PM-driven for PM and ~0 for EX.",
}

out = {"params": {"N_MAX": N_MAX, "N_TR": N_TR, "EPS": EPS, "LAM_PM": LAM_PM,
                   "M": M, "SEEDS": SEEDS, "L1": L1, "L2": L2},
       "curves": curves, "plane": plane, "rescue": rescue, "anchors": anchors}
with open(os.path.join(OUT, "SIM.json"), "w") as f:
    json.dump(out, f, indent=2)

# ---- console summary --------------------------------------------------------
print("\n=== collapse thresholds n* (accuracy crosses 0.5) ===")
for k, v in curves.items():
    print(f"  {k:28s}  n* = {v['nstar']:.1f}")
print(f"\nerror-horizon (steps) = {err_horizon:.1f}  ;  PM boundary = {N_TR}")
print("\n=== 2D plane (w: elasticity, perturbation-sensitivity) ===")
for w, e, p in zip(plane["w"], plane["elasticity"], plane["pert_sens"]):
    print(f"  w={w:.2f}   E_L={e:+.2f}   S_d={p:+.2f}")
print("\n=== budget-rescue (recovered fraction vs w) ===")
for w, rec in zip(rescue["w"], rescue["recovered"]):
    print(f"  w={w:.2f}   recovered={rec:.2f}")
print("\nwrote", os.path.join(OUT, "SIM.json"))
