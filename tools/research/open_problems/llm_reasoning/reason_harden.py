#!/usr/bin/env python3
"""Discovery #7 HARDENING — does the reasoning-collapse 2D diagnostic survive?

Three stress tests attacking the three obvious objections to the finding.

H1  Finite-sample measurability. The diagnostic is a *measurement protocol*
    (E_L = dn*/dL, S_delta, budget-rescue -> w). Real benchmarks estimate accuracy from a
    finite number of problems per complexity. Can you still (a) separate the pattern-matching
    camp (w=0) from the budget-limited-reasoning camp (w=1) on the budget axis, and (b) recover
    the executor weight w, from realistic sample sizes? Find the minimum instances/cell.

H2  Functional-form robustness. The clean result might be an artifact of specific forms.
    Re-run the (E_L, S_delta) plane under: (baseline) hard budget + logistic PM + geometric
    step-error; (soft budget) graceful output truncation sigma((L-n)/s) -- models answer
    compression, which the rebuttal's v2 noted; (power-law PM) template coverage (n_tr/n)^gamma;
    (stretched-exp difficulty) success exp(-(n/n0)^kappa). The orthogonal-axes structure must
    survive.

H3  Identifiability bound (the honest refinement). The budget axis identifies reasoning only
    when the *token budget* is the binding constraint. For a pure executor (w=1) sweep the
    per-step error eps: as the error-horizon H=ln2/(-ln(1-eps)) falls below the budget,
    error-compounding -- not tokens -- binds, so budget-rescue -> 0 and a genuine reasoner looks
    budget-insensitive (masked). Map the faithful region where budget-rescue tracks w.

Writes output/open_problems/llm_reasoning/HARDEN.json. CPU-only, < 2 min.
"""
import json, os
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/llm_reasoning"
os.makedirs(OUT, exist_ok=True)

N_MAX = 40
N_GRID = np.arange(1, N_MAX + 1)
N_TR = 12; W_TR = 1.2; EPS0 = 0.03; LAM_PM = 2.0

# ---------- mechanism library (functional-form variants for H2) --------------
def pm_logistic(n, delta):   return 1.0/(1.0+np.exp((n-N_TR)/W_TR)) * np.exp(-LAM_PM*delta)
def pm_powerlaw(n, delta, g=3.0):
    return np.clip((N_TR/np.maximum(n,1e-9))**g, 0, 1) * np.exp(-LAM_PM*delta)

def ex_hard(n, L, eps=EPS0):   return np.where(n<=L, (1-eps)**n, 0.0)
def ex_soft(n, L, eps=EPS0, s=1.5):
    # graceful truncation: logistic output-length penalty instead of a hard cliff
    return (1-eps)**n / (1.0+np.exp((n-L)/s))
def ex_stretch(n, L, eps=EPS0, n0=22.0, kappa=1.6):
    # stretched-exponential difficulty (not geometric), still hard-budget capped
    return np.where(n<=L, np.exp(-(n/n0)**kappa), 0.0)

def mix_prob(n, L, w, delta, pmf, exf, eps=EPS0):
    return w*exf(n, L, eps) + (1-w)*pmf(n, delta)

def half_cross(acc, ns):
    acc = np.asarray(acc); below = np.where(acc < 0.5)[0]
    if len(below) == 0: return float(ns[-1])
    i = below[0]
    if i == 0: return float(ns[0])
    x0,x1,y0,y1 = ns[i-1],ns[i],acc[i-1],acc[i]
    return float(x1) if y0==y1 else float(x0+(0.5-y0)*(x1-x0)/(y1-y0))

def elasticity(w, pmf, exf, Ls=(8,12,16,20), eps=EPS0):
    nst = [half_cross([mix_prob(int(n),int(L),w,0.0,pmf,exf,eps) for n in N_GRID], N_GRID) for L in Ls]
    return np.polyfit(Ls, nst, 1)[0]

def pert_sens(w, pmf, exf, nmid=8, eps=EPS0):
    a0 = mix_prob(nmid,1000,w,0.0,pmf,exf,eps); a1 = mix_prob(nmid,1000,w,1.0,pmf,exf,eps)
    return a0-a1

def rescue_fraction(w, pmf, exf, L1=14, L2=28, eps=EPS0):
    band = (N_GRID>L1)&(N_GRID<=L2)
    a1 = np.array([mix_prob(int(n),L1,w,0.0,pmf,exf,eps) for n in N_GRID])
    a2 = np.array([mix_prob(int(n),L2,w,0.0,pmf,exf,eps) for n in N_GRID])
    gained = (a2[band]-a1[band]).clip(min=0).sum()
    head = (1.0-a1[band]).clip(min=0).sum()
    return gained/head if head>0 else 0.0

out = {}

# ================= H1: finite-sample measurability ==========================
print("H1: finite-sample measurability ...")
def sample_acc(n, L, w, delta, m_inst, rng, pmf=pm_logistic, exf=ex_hard, eps=EPS0):
    p = mix_prob(n, L, w, delta, pmf, exf, eps)
    return (rng.random(m_inst) < p).mean()

M_GRID = [20, 50, 100, 200, 500]
TRIALS = 300
Ls = (8,12,16,20)
h1 = {"m_inst": M_GRID,
      "EL_pm_mean": [], "EL_pm_lo": [], "EL_pm_hi": [],
      "EL_ex_mean": [], "EL_ex_lo": [], "EL_ex_hi": [],
      "what_mean": [], "what_lo": [], "what_hi": []}
# calibration: recovered-w from rescue uses true analytic rescue(w) curve (monotone) inverted
w_cal = np.linspace(0,1,101)
rescue_cal = np.array([rescue_fraction(w, pm_logistic, ex_hard) for w in w_cal])
def invert_w(r):
    return float(np.interp(r, rescue_cal, w_cal))
for m_inst in M_GRID:
    el_pm, el_ex, what = [], [], []
    for t in range(TRIALS):
        rng = np.random.default_rng(10_000 + t)
        # elasticity for pure PM (w=0) and pure EX (w=1)
        for wval, store in ((0.0, el_pm), (1.0, el_ex)):
            nst = []
            for L in Ls:
                acc = [sample_acc(int(n), int(L), wval, 0.0, m_inst, rng) for n in N_GRID]
                nst.append(half_cross(acc, N_GRID))
            store.append(np.polyfit(Ls, nst, 1)[0])
        # recover w at a true mid value w=0.5 from the budget-rescue estimate
        band = (N_GRID>14)&(N_GRID<=28)
        a1 = np.array([sample_acc(int(n),14,0.5,0.0,m_inst,rng) for n in N_GRID])
        a2 = np.array([sample_acc(int(n),28,0.5,0.0,m_inst,rng) for n in N_GRID])
        g = (a2[band]-a1[band]).clip(min=0).sum(); hd=(1.0-a1[band]).clip(min=0).sum()
        what.append(invert_w(g/hd if hd>0 else 0.0))
    for arr, pre in ((el_pm,"EL_pm"),(el_ex,"EL_ex"),(what,"what")):
        a = np.array(arr)
        h1[pre+"_mean"].append(float(a.mean()))
        h1[pre+"_lo"].append(float(np.percentile(a,2.5)))
        h1[pre+"_hi"].append(float(np.percentile(a,97.5)))
# minimum m_inst where the PM and EX elasticity 95% intervals separate
sep = None
for i,m in enumerate(M_GRID):
    if h1["EL_pm_hi"][i] < h1["EL_ex_lo"][i]:
        sep = m; break
h1["min_minst_separates"] = sep
out["H1"] = h1
print("  min instances/cell to separate camps on the budget axis:", sep)
print("  recovered w (true 0.5):", [round(x,3) for x in h1["what_mean"]])

# ================= H2: functional-form robustness ===========================
print("H2: functional-form robustness ...")
variants = {
    "baseline (hard budget, logistic PM)": (pm_logistic, ex_hard),
    "soft budget (answer compression)":    (pm_logistic, ex_soft),
    "power-law PM coverage":               (pm_powerlaw, ex_hard),
    "stretched-exp difficulty":            (pm_logistic, ex_stretch),
}
W_GRID = np.linspace(0,1,11)
h2 = {"w": W_GRID.tolist(), "variants": {}}
for name,(pmf,exf) in variants.items():
    el = [float(elasticity(w, pmf, exf)) for w in W_GRID]
    ps = [float(pert_sens(w, pmf, exf)) for w in W_GRID]
    h2["variants"][name] = {"elasticity": el, "pert_sens": ps,
                            "EL_pm": el[0], "EL_ex": el[-1], "Sd_pm": ps[0], "Sd_ex": ps[-1]}
    print(f"  {name:38s} corner PM(E_L={el[0]:.2f},S={ps[0]:.2f}) EX(E_L={el[-1]:.2f},S={ps[-1]:.2f})")
out["H2"] = h2

# ================= H3: identifiability bound ================================
print("H3: identifiability bound (tokens vs error-compounding) ...")
EPS_GRID = np.array([0.005,0.01,0.02,0.03,0.05,0.08,0.12,0.18,0.25])
L2 = 28
h3 = {"eps": EPS_GRID.tolist(), "error_horizon": [], "ratio_H_over_L": [],
      "rescue_w1": [], "EL_w1": [], "rescue_w05": []}
for eps in EPS_GRID:
    H = np.log(2)/(-np.log(1-eps))
    h3["error_horizon"].append(float(H))
    h3["ratio_H_over_L"].append(float(H/L2))
    h3["rescue_w1"].append(float(rescue_fraction(1.0, pm_logistic, ex_hard, eps=eps)))
    h3["rescue_w05"].append(float(rescue_fraction(0.5, pm_logistic, ex_hard, eps=eps)))
    h3["EL_w1"].append(float(elasticity(1.0, pm_logistic, ex_hard, eps=eps)))
out["H3"] = h3
print("  eps, H/L, rescue(w=1), E_L(w=1):")
for i,eps in enumerate(EPS_GRID):
    print(f"    eps={eps:.3f}  H/L={h3['ratio_H_over_L'][i]:.2f}  rescue={h3['rescue_w1'][i]:.2f}  E_L={h3['EL_w1'][i]:.2f}")

with open(os.path.join(OUT,"HARDEN.json"),"w") as f:
    json.dump(out, f, indent=2)
print("\nwrote", os.path.join(OUT,"HARDEN.json"))
