#!/usr/bin/env python3
"""Hardening for Discovery #9 — stress-test the per-eigendirection fingerprint diagnostic.

H1. Finite-sample classification: from a NOISY measured fingerprint (m probe contexts/direction),
    can we correctly identify which mechanism (GD / preconditioned-GD / ridge / OLS) produced it?
    Accuracy vs m. Shows the diagnostic is practically usable, not a population-limit curiosity.
H2. Mixtures / algorithm selection: a learner that blends alpha*GD + (1-alpha)*ridge. Does the
    fingerprint recover alpha unbiasedly across alpha in [0,1]? Addresses "not a pure mechanism".
H3. Distributional robustness: does the GD-vs-ridge separation survive heavy-tailed (Student-t)
    covariates, a power-law spectrum, and a momentum-GD variant, or is it a Gaussian/vanilla-GD
    artifact?

Writes output/open_problems/icl_gradient_descent/HARDEN.json. CPU-only, a few minutes.
"""
import json, os
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/icl_gradient_descent"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

D = 20
SIGMA_NOISE = 0.5
TAU = 1.0
LAM_R = SIGMA_NOISE**2 / TAU**2
ETA, T_GD = 0.3, 8

def spectrum(kappa, kind="geom", d=D):
    if kind == "geom":
        lam = np.geomspace(1.0, 1.0/kappa, d)
    else:  # power-law: lambda_i ~ 1/i  (condition number ~ d)
        lam = (np.arange(1, d+1).astype(float))**(-1.0)
    return lam / lam.mean()

def draw_X(n, lam, dist="gauss"):
    L = np.sqrt(lam)
    if dist == "gauss":
        Z = rng.standard_normal((n, len(lam)))
    else:  # student-t, df=3, standardized to unit variance
        df = 3.0
        Z = rng.standard_t(df, size=(n, len(lam))) / np.sqrt(df/(df-2))
    return Z * L

def context(n, lam, w, dist="gauss"):
    X = draw_X(n, lam, dist); y = X @ w + SIGMA_NOISE * rng.standard_normal(n)
    return X, y

# ---- estimators ----
def gd(X, y, T=T_GD, eta=ETA):
    n = len(y); w = np.zeros(X.shape[1])
    for _ in range(T): w -= eta*(X.T@(X@w - y))/n
    return w
def gd_mom(X, y, T=T_GD, eta=ETA, beta=0.6):
    n = len(y); w = np.zeros(X.shape[1]); v = np.zeros_like(w)
    for _ in range(T):
        g = (X.T@(X@w - y))/n; v = beta*v + g; w -= eta*v
    return w
def pgd(X, y, lam, T=T_GD, eta=ETA):
    n = len(y); w = np.zeros(X.shape[1]); P = 1.0/lam
    for _ in range(T): w -= eta*P*((X.T@(X@w - y))/n)
    return w
def ridge(X, y, lr=LAM_R):
    n, d = X.shape; return np.linalg.solve(X.T@X/n + lr*np.eye(d), X.T@y/n)
def ols(X, y): return np.linalg.pinv(X)@y

def fingerprint(est, lam, n, reps, dist="gauss"):
    d = len(lam); m = np.zeros(d)
    for i in range(d):
        w = np.zeros(d); w[i] = 1.0; acc = 0.0
        for _ in range(reps):
            X, y = context(n, lam, w, dist); acc += est(X, y)[i]
        m[i] = acc/reps
    return m

# closed-form templates
def tmpl_gd(lam, T, eta): return 1-(1-eta*lam)**T
def tmpl_ridge(lam, lr): return lam/(lam+lr)
def best_gd(meas, lam):
    best=(1e9,None)
    for T in range(1,60):
        for e in [0.2,0.25,0.3,0.35,0.4]:
            r=np.linalg.norm(meas-tmpl_gd(lam,T,e))
            if r<best[0]: best=(r,(T,e))
    return best
def best_ridge(meas, lam):
    best=(1e9,None)
    for lr in np.geomspace(1e-3,1e2,300):
        r=np.linalg.norm(meas-tmpl_ridge(lam,lr))
        if r<best[0]: best=(r,lr)
    return best
def best_pgd(meas, lam):
    best=(1e9,None)
    for T in range(1,60):
        for e in [0.2,0.25,0.3,0.35,0.4]:
            r=np.linalg.norm(meas-np.full_like(lam,1-(1-e)**T))
            if r<best[0]: best=(r,(T,e))
    return best
def best_ols(meas, lam): return (np.linalg.norm(meas-1.0), None)

def classify(meas, lam):
    scores = {"gd":best_gd(meas,lam)[0], "pgd":best_pgd(meas,lam)[0],
              "ridge":best_ridge(meas,lam)[0], "ols":best_ols(meas,lam)[0]}
    return min(scores, key=scores.get)

# =================== H1: finite-sample classification ===================
lam50 = spectrum(50.0)
mechs = {"gd": lambda X,y: gd(X,y), "pgd": lambda X,y: pgd(X,y,lam50),
         "ridge": lambda X,y: ridge(X,y), "ols": lambda X,y: ols(X,y)}
ms = [5,10,25,50,100,250]
n_ctx = 200
trials = 40
H1 = {"m": ms, "overall": [], "by_mech": {k: [] for k in mechs}}
for m in ms:
    correct = {k:0 for k in mechs}; tot = {k:0 for k in mechs}
    for _ in range(trials):
        for name, est in mechs.items():
            meas = fingerprint(est, lam50, n_ctx, m)
            pred = classify(meas, lam50)
            tot[name]+=1; correct[name]+= (pred==name)
    H1["overall"].append(sum(correct.values())/sum(tot.values()))
    for k in mechs: H1["by_mech"][k].append(correct[k]/tot[k])
H1["nondegenerate"] = [np.mean([H1["by_mech"][k][i] for k in ("gd","pgd","ridge")])
                       for i in range(len(ms))]  # excl. OLS = the flat-at-1 horizon case
print("H1 classification accuracy vs probe contexts m:")
print("  m:      ", ms)
print("  overall:", [round(x,2) for x in H1["overall"]])
for k in mechs: print(f"  {k:5s}:  ", [round(x,2) for x in H1['by_mech'][k]])

# =================== H2: mixture (alpha*GD + (1-alpha)*ridge) recovery ===================
def mixture(X,y,alpha): return alpha*gd(X,y) + (1-alpha)*ridge(X,y)
alphas = [0.0,0.2,0.4,0.5,0.6,0.8,1.0]
gd_cf = tmpl_gd(lam50, T_GD, ETA); rid_cf = tmpl_ridge(lam50, LAM_R)
A = np.vstack([gd_cf, rid_cf]).T       # fit meas ~ a*gd_cf + b*rid_cf, alpha_hat = a/(a+b)
H2 = {"alpha": alphas, "alpha_hat_mean": [], "alpha_hat_lo": [], "alpha_hat_hi": []}
for al in alphas:
    ests=[]
    for _ in range(60):
        meas = fingerprint(lambda X,y: mixture(X,y,al), lam50, 200, 40)
        coef,_,_,_ = np.linalg.lstsq(A, meas, rcond=None)
        a,b = coef; ests.append(a/(a+b) if (a+b)!=0 else np.nan)
    ests=np.array(ests)
    H2["alpha_hat_mean"].append(float(np.nanmean(ests)))
    H2["alpha_hat_lo"].append(float(np.nanpercentile(ests,10)))
    H2["alpha_hat_hi"].append(float(np.nanpercentile(ests,90)))
print("\nH2 mixture recovery: alpha_true -> alpha_hat")
for i,al in enumerate(alphas):
    print(f"  {al:.1f} -> {H2['alpha_hat_mean'][i]:.2f}  [{H2['alpha_hat_lo'][i]:.2f},{H2['alpha_hat_hi'][i]:.2f}]")

# =================== H3: distributional / variant robustness ===================
# Metric (consistent with the main finding, Panel C): how well can the BEST-FIT ridge mimic the
# measured GD fingerprint? residual ~0 => GD indistinguishable from ridge; residual > 0 => GD is
# identifiable as non-ridge. Robust (median) fingerprint, since heavy-tailed covariates occasionally
# destabilize fixed-step GD on an unlucky context.
def robust_fingerprint(est, lam, n, reps, dist="gauss"):
    d = len(lam); m = np.zeros(d)
    for i in range(d):
        w = np.zeros(d); w[i] = 1.0; vals = []
        for _ in range(reps):
            X, y = context(n, lam, w, dist); vals.append(est(X, y)[i])
        m[i] = np.median(vals)
    return m
def gd_identifiability(lam, dist="gauss", gd_est=None, n=400, reps=120):
    g = robust_fingerprint(gd_est or (lambda X,y: gd(X,y)), lam, n, reps, dist)
    resid, _ = best_ridge(g, lam)
    return float(resid/(np.linalg.norm(g)+1e-9)), g.tolist()
settings = {}
sep, g1 = gd_identifiability(spectrum(50,"geom"), "gauss");                 settings["gauss_geom"]     = sep
sep_t, g2 = gd_identifiability(spectrum(50,"geom"), "t");                   settings["student_t"]      = sep_t
sep_p, g3 = gd_identifiability(spectrum(50,"power"), "gauss");              settings["power_law"]      = sep_p
sep_m, g4 = gd_identifiability(spectrum(50,"geom"), gd_est=lambda X,y: gd_mom(X,y)); settings["momentum_gd"] = sep_m
sep_iso, _ = gd_identifiability(np.ones(D), "gauss");                       settings["isotropic_ctrl"] = sep_iso
mom_class = classify(np.array(g4), spectrum(50,"geom"))
H3 = {"identifiability": settings, "momentum_classified_as": mom_class,
      "lam_geom": spectrum(50,"geom").tolist(), "lam_power": spectrum(50,"power").tolist(),
      "gd_gauss": g1, "gd_t": g2, "gd_power": g3, "gd_mom": g4}
print("\nH3 GD identifiability (best-ridge-fit residual; ~0 = looks like ridge, >0 = distinguishable):")
for k,v in settings.items(): print(f"  {k:16s}: {v:.3f}")
print("  momentum-GD classified as:", mom_class)

json.dump({"H1": H1, "H2": H2, "H3": H3,
           "params": {"D": D, "kappa": 50, "eta": ETA, "T_GD": T_GD, "lam_r": LAM_R,
                      "n_ctx": n_ctx}},
          open(os.path.join(OUT,"HARDEN.json"),"w"), indent=2)
print("\nwrote", os.path.join(OUT,"HARDEN.json"))
