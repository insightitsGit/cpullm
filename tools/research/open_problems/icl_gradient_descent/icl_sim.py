#!/usr/bin/env python3
"""Discovery #9 — Is in-context learning literally gradient descent?

von Oswald/Akyurek/Dai: a (linear-attention) transformer doing in-context learning (ICL) on linear
regression implements gradient descent (GD) in its forward pass. Pushback (Shen; Mahankali; Deutch;
Bayesian-prism work): pretrained transformers instead match ridge / Bayes-optimal regression, or a
higher-order method. Both camps compare by OUTPUT MATCHING on Gaussian in-context regression.

Claim here: output matching is UNDER-IDENTIFIED. On well-conditioned (near-isotropic) covariates,
T-step GD, preconditioned GD, ridge, and OLS/Bayes all produce nearly the same predictions, so
"ICL = GD" and "ICL = ridge/Bayes" coincide and cannot be told apart from loss curves. They DIVERGE
under an anisotropic covariate spectrum, and the per-eigendirection recovered-weight curve
m_i = hat_w_i / w_i vs eigenvalue lambda_i is a POSITIVE fingerprint of the mechanism:

  plain T-step GD (lr eta):     m_i = 1 - (1 - eta*lambda_i)^T      (geometric in step count;
                                                                    small-lambda directions lag)
  preconditioned GD (P=Sigma^-1): m_i = 1 - (1 - eta)^T             (flat across i -> looks like ridge)
  ridge / Bayes (reg lambda_r): m_i = lambda_i / (lambda_i + lambda_r)  (shrinkage)
  OLS (n -> inf):               m_i = 1                             (flat at 1)

Measuring m_i vs lambda_i identifies the mechanism and recovers the effective GD step count T.
We verify by (A) showing loss curves coincide in the isotropic regime, (B) recovering each mechanism's
fingerprint by Monte-Carlo probing, (C) quantifying GD-vs-ridge distinguishability vs condition number
and recovering T from a GD learner's fingerprint.

Writes output/open_problems/icl_gradient_descent/ICL.json. CPU-only, < 1 min.
"""
import json, os
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/icl_gradient_descent"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(0)

D = 20                      # dimension
SIGMA_NOISE = 0.5           # label noise std
TAU = 1.0                   # prior std of true weights (Bayes: lambda_r = sigma^2/tau^2)

def spectrum(kappa, d=D):
    """eigenvalues geometric from 1 down to 1/kappa, mean-normalized to 1."""
    lam = np.geomspace(1.0, 1.0/kappa, d)
    return lam / lam.mean()

# ---------- in-context estimators given a context (X: n x d, y: n) ----------
def gd(X, y, T, eta):
    n = len(y); w = np.zeros(X.shape[1])
    for _ in range(T):
        w -= eta * (X.T @ (X @ w - y)) / n
    return w

def pgd(X, y, T, eta, Sig):
    n = len(y); w = np.zeros(X.shape[1]); P = np.diag(1.0/np.diag(Sig))
    for _ in range(T):
        w -= eta * P @ ((X.T @ (X @ w - y)) / n)
    return w

def ridge(X, y, lam_r):
    n, d = X.shape
    return np.linalg.solve(X.T @ X / n + lam_r*np.eye(d), X.T @ y / n)

def ols(X, y):
    return np.linalg.pinv(X) @ y

def draw_context(n, Sig, w):
    L = np.sqrt(np.diag(Sig))
    X = rng.standard_normal((n, len(w))) * L
    y = X @ w + SIGMA_NOISE * rng.standard_normal(n)
    return X, y

# ---------- (B) recover per-eigendirection fingerprint m_i = E[hat_w_i]/w_i ----------
def fingerprint(estimator, n, Sig, reps=400):
    """probe each direction with true w = e_i; average hat_w_i over contexts."""
    d = len(np.diag(Sig)); m = np.zeros(d)
    for i in range(d):
        w = np.zeros(d); w[i] = 1.0
        acc = 0.0
        for _ in range(reps):
            X, y = draw_context(n, Sig, w)
            acc += estimator(X, y)[i]
        m[i] = acc/reps
    return m

kappa_fp = 50.0
Sig = np.diag(spectrum(kappa_fp))
lam = np.diag(Sig)
n_fp = 400
T_gd, eta_gd = 8, 0.3          # eta < 2/lambda_max for GD stability on every eigendirection
lam_r = SIGMA_NOISE**2 / TAU**2
fp = {
    "lambda": lam.tolist(),
    "gd":      fingerprint(lambda X,y: gd(X,y,T_gd,eta_gd), n_fp, Sig).tolist(),
    "pgd":     fingerprint(lambda X,y: pgd(X,y,T_gd,eta_gd,Sig), n_fp, Sig).tolist(),
    "ridge":   fingerprint(lambda X,y: ridge(X,y,lam_r), n_fp, Sig).tolist(),
    "ols":     fingerprint(lambda X,y: ols(X,y), n_fp, Sig).tolist(),
    # closed forms
    "gd_cf":    (1-(1-eta_gd*lam)**T_gd).tolist(),
    "pgd_cf":   (np.full_like(lam, 1-(1-eta_gd)**T_gd)).tolist(),
    "ridge_cf": (lam/(lam+lam_r)).tolist(),
    "ols_cf":   np.ones_like(lam).tolist(),
    "params": {"kappa": kappa_fp, "n": n_fp, "T": T_gd, "eta": eta_gd, "lam_r": lam_r},
}

# ---------- (A) isotropic regime: loss curves of the tuned mechanisms coincide ----------
def test_mse(estimator, n, Sig, w_fun, reps=300, n_test=200):
    err = []
    for _ in range(reps):
        w = w_fun()
        X, y = draw_context(n, Sig, w)
        wh = estimator(X, y)
        Xt, yt = draw_context(n_test, Sig, w)
        err.append(np.mean((Xt @ wh - yt)**2))
    return float(np.mean(err))

Sig_iso = np.eye(D)
w_fun = lambda: rng.standard_normal(D) * TAU
ns = [40, 80, 160, 320, 640]          # n >= 2d: past the interpolation threshold, all well-posed
bayes_floor = SIGMA_NOISE**2
curves = {"n": ns, "gd": [], "pgd": [], "ridge": [], "ols": []}
for n in ns:
    # tune each mechanism's hyperparam to its best test MSE at this n (grid search)
    best = {}
    for name, fam in [("gd", "gd"), ("pgd", "pgd"), ("ridge", "ridge"), ("ols", "ols")]:
        if fam == "ols":
            best[name] = test_mse(lambda X,y: ols(X,y), n, Sig_iso, w_fun)
        elif fam == "ridge":
            best[name] = min(test_mse(lambda X,y: ridge(X,y,lr), n, Sig_iso, w_fun)
                             for lr in [0.01,0.03,0.1,0.3,1.0,3.0])
        elif fam == "gd":
            best[name] = min(test_mse(lambda X,y: gd(X,y,T,0.2), n, Sig_iso, w_fun)
                             for T in [1,2,4,8,16,32,64])
        else:  # pgd
            best[name] = min(test_mse(lambda X,y: pgd(X,y,T,0.2,Sig_iso), n, Sig_iso, w_fun)
                             for T in [1,2,4,8,16,32,64])
    for k in ["gd","pgd","ridge","ols"]:
        curves[k].append(best[k])
curves["bayes_floor"] = bayes_floor

# ---------- (C1) GD-vs-ridge distinguishability vs condition number ----------
def best_ridge_fit(g, lam):
    """min over lambda_r of ||g - lam/(lam+lambda_r)||, normalized; returns residual."""
    grid = np.geomspace(1e-3, 1e2, 400)
    res = [np.linalg.norm(g - lam/(lam+lr)) for lr in grid]
    return float(min(res)/ (np.linalg.norm(g)+1e-12))
kappas = [1,2,5,10,20,50,100,200]
disting = []
for kap in kappas:
    l = spectrum(kap)
    g = 1-(1-eta_gd*l)**T_gd                 # plain-GD fingerprint
    disting.append(best_ridge_fit(g, l))

# ---------- (C2) recover effective step count T from a GD fingerprint ----------
# Identifiable only while the slow (small-lambda) directions have NOT yet converged; once GD has
# converged on every measurable direction the fingerprint is flat~1 and T is no longer identifiable
# (GD becomes indistinguishable from OLS/ridge) -- a built-in identifiability horizon.
Ts_true = [1,2,3,4,6,8,12,16,24,32]
Sig_c = np.diag(spectrum(kappa_fp)); lam_c = np.diag(Sig_c)
rec = []
for Tt in Ts_true:
    g = fingerprint(lambda X,y: gd(X,y,Tt,eta_gd), 500, Sig_c, reps=300)  # noisy measured fingerprint
    best_err, best_T = 1e9, None
    for Tc in range(1, 80):
        for ec in [0.2,0.25,0.3,0.35,0.4]:
            pred = 1-(1-ec*lam_c)**Tc
            e = np.linalg.norm(g-pred)
            if e < best_err: best_err, best_T = e, Tc
    rec.append(best_T)
# identifiability horizon T*: largest true T whose slowest direction is still < 90% converged
lam_min = lam_c.min()
T_star = int(np.log(0.1)/np.log(1-eta_gd*lam_min))

out = {"fingerprint": fp, "loss_curves": curves,
       "distinguishability": {"kappa": kappas, "residual": disting},
       "step_recovery": {"T_true": Ts_true, "T_hat": rec, "T_star": T_star}}
json.dump(out, open(os.path.join(OUT, "ICL.json"), "w"), indent=2)

# ---------- console ----------
print("=== (A) isotropic: tuned mechanisms' test MSE (should nearly coincide, ~Bayes floor",
      round(bayes_floor,3), ") ===")
print(" n     gd     pgd    ridge   ols")
for i,n in enumerate(ns):
    print(f" {n:4d}  {curves['gd'][i]:.3f}  {curves['pgd'][i]:.3f}  {curves['ridge'][i]:.3f}  {curves['ols'][i]:.3f}")
print("\n=== (B) anisotropic fingerprint m_i vs lambda (kappa=50) : distinct shapes ===")
print(" lambda   gd     pgd    ridge  ols")
for j in range(0, D, 4):
    print(f" {lam[j]:6.3f}  {fp['gd'][j]:.2f}  {fp['pgd'][j]:.2f}  {fp['ridge'][j]:.2f}  {fp['ols'][j]:.2f}")
print("\n=== (C1) GD-vs-ridge distinguishability vs condition number ===")
print(" kappa:", kappas)
print(" resid:", [round(x,3) for x in disting], " (0 = indistinguishable)")
print("\n=== (C2) recover effective GD step count (identifiable up to horizon T* =", T_star, ") ===")
print(" T_true:", Ts_true)
print(" T_hat :", rec)
print("\nwrote", os.path.join(OUT,"ICL.json"))
