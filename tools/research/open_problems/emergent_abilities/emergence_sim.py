#!/usr/bin/env python3
"""Discovery #8 — Emergent abilities: real, or a metric mirage?

Wei et al. report capabilities that 'emerge' as sharp, unpredictable jumps at scale.
Schaeffer et al. ('Are Emergent Abilities a Mirage?') argue the jump is an artifact of a
DISCONTINUOUS metric (exact-match over many tokens): a smoothly-improving model looks
emergent under exact-match but gradual under a smooth metric.

We reconcile and go one step further than 'it's a mirage' by giving a POSITIVE test that
separates a metric mirage from a genuine phase transition.

Model. Underlying per-step capability p(x) rises smoothly with log-compute x (sigmoid). A
task needs k correct steps; exact-match accuracy = p(x)^k. A smooth metric measures p(x).
A GENUINE transition instead has a near-discontinuous p_true(x) (a circuit forming).

Two clean, measurable diagnostics separate the two:
  * Apparent emergence THRESHOLD x_k (the compute where exact-match accuracy crosses 1/2).
    For a smooth capability, x_k = x0 + w*logit(0.5^(1/k)) ~ x0 + w*ln(k) : it SHIFTS to larger
    scale as task length k grows -- harder tasks only *appear* to emerge later, because the floor
    is the metric, not the capability. For a genuine transition, x_k is k-INVARIANT (pinned to the
    real critical compute). The shift magnitude directly measures the underlying transition width.
  * Smooth-metric SHARPNESS = max slope of the capability curve under a smooth metric. A mirage is
    gradual there (small); a genuine transition stays sharp.  'Does the jump survive a smooth
    metric, and is its location independent of task length?'  mirage: no / shifts.  real: yes / fixed.

Writes output/open_problems/emergent_abilities/EMERGENCE.json. CPU-only, < 1 min.
"""
import json, os
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/emergent_abilities"
os.makedirs(OUT, exist_ok=True)

X = np.linspace(-6, 6, 1201)          # log-compute axis (arbitrary units), fine grid
W_SMOOTH = 1.0                        # smooth underlying capability width
W_TRUE   = 0.15                       # genuine near-discontinuous transition width
X0 = 0.0

def p_smooth(x):  return 1.0/(1.0+np.exp(-(x-X0)/W_SMOOTH))
def p_true(x):    return 1.0/(1.0+np.exp(-(x-X0)/W_TRUE))

def sharpness(acc):
    """max slope d(acc)/dx of a curve on grid X."""
    return float(np.max(np.gradient(acc, X)))

def threshold_x(acc, frac=0.5):
    """compute x where acc first crosses frac*max(acc) (apparent emergence point)."""
    tgt = frac*acc.max()
    above = np.where(acc >= tgt)[0]
    if len(above) == 0: return float(X[-1])
    i = above[0]
    if i == 0: return float(X[0])
    x0,x1,y0,y1 = X[i-1],X[i],acc[i-1],acc[i]
    return float(x1) if y1==y0 else float(x0+(tgt-y0)*(x1-x0)/(y1-y0))

# ---- Panel A: the Schaeffer picture (smooth capability, metric makes the jump) ----
KS = [1, 5, 20, 50]
curves = {"x": X.tolist(), "p_smooth": p_smooth(X).tolist(), "em": {}, "smooth_metric": p_smooth(X).tolist()}
for k in KS:
    curves["em"][str(k)] = (p_smooth(X)**k).tolist()

# finite-sample CI bands for a couple of example k (realistic benchmark of M problems)
def em_sample(k, M, seed):
    rng = np.random.default_rng(seed)
    # vectorized: for each x, M problems each needs k correct steps ~ Bernoulli(p)
    p = p_smooth(X)[:, None]                        # (nx,1)
    solved = (rng.random((len(X), M, k)) < p[..., None]).all(axis=2)  # (nx,M)
    return solved.mean(axis=1)
BANDS = {}
for k in [20]:
    arr = np.array([em_sample(k, 200, 100+s) for s in range(20)])
    BANDS[str(k)] = {"lo": np.percentile(arr,2.5,axis=0).tolist(),
                     "hi": np.percentile(arr,97.5,axis=0).tolist()}
curves["bands"] = BANDS

# ---- Panel B: apparent emergence THRESHOLD vs k (the diagnostic) ----
KGRID = [1,2,3,5,8,12,20,30,50,80]
thr = {"k": KGRID, "mirage_thr": [], "mirage_thr_closed": [], "real_thr": []}
for k in KGRID:
    thr["mirage_thr"].append(threshold_x(p_smooth(X)**k))
    thr["real_thr"].append(threshold_x(p_true(X)**k))
    # closed form: x_k = x0 + w*logit(0.5^{1/k})
    q = 0.5**(1.0/k)
    thr["mirage_thr_closed"].append(float(X0 + W_SMOOTH*np.log(q/(1-q))))
# shift measures the underlying width: Delta x over k=1..max / logit(0.5^{1/kmax})
shift_mirage = thr["mirage_thr"][-1] - thr["mirage_thr"][0]
shift_real   = thr["real_thr"][-1]  - thr["real_thr"][0]
thr["shift_mirage"] = float(shift_mirage); thr["shift_real"] = float(shift_real)

# ---- smooth-metric sharpness: k-invariant separator ----
sharp = {"smooth_metric_mirage": sharpness(p_smooth(X)),
         "smooth_metric_real":   sharpness(p_true(X))}

# ---- Panel C: the metric-swap test (2 ground truths x 2 metrics), k=20 ----
k = 20
swap = {
    "smooth_GT": {"exact_match": sharpness(p_smooth(X)**k), "smooth_metric": sharpness(p_smooth(X))},
    "true_transition_GT": {"exact_match": sharpness(p_true(X)**k), "smooth_metric": sharpness(p_true(X))},
}

out = {"params": {"W_SMOOTH": W_SMOOTH, "W_TRUE": W_TRUE, "KS": KS, "KGRID": KGRID},
       "curves": curves, "threshold_vs_k": thr, "smooth_metric_sharpness": sharp, "metric_swap": swap}
json.dump(out, open(os.path.join(OUT,"EMERGENCE.json"),"w"), indent=2)

# ---- console summary ----
print("=== apparent emergence threshold x_k vs task length k ===")
print(" k    mirage x_k   closed    genuine x_k")
for i,kk in enumerate(KGRID):
    print(f" {kk:3d}   {thr['mirage_thr'][i]:8.3f}   {thr['mirage_thr_closed'][i]:7.3f}   {thr['real_thr'][i]:8.3f}")
print(f"\nthreshold SHIFT over k=1..80:  mirage={thr['shift_mirage']:.2f}  (approx w*ln(80/ln2))   "
      f"genuine={thr['shift_real']:.2f}  (approx w_true-scaled)")
print(f"ratio of shifts = {thr['shift_mirage']/max(thr['shift_real'],1e-9):.1f}x")
print("\n=== smooth-metric sharpness (k-invariant separator) ===")
print(f"  smooth capability (mirage)   : {sharp['smooth_metric_mirage']:.3f}")
print(f"  genuine transition (real)    : {sharp['smooth_metric_real']:.3f}   "
      f"-> {sharp['smooth_metric_real']/sharp['smooth_metric_mirage']:.1f}x sharper, survives the smooth metric")
print("\n=== metric-swap test (k=20): sharpness ===")
for gt,v in swap.items():
    print(f"  {gt:22s}  exact-match={v['exact_match']:8.2f}   smooth-metric={v['smooth_metric']:.3f}")
print("\nwrote", os.path.join(OUT,"EMERGENCE.json"))
