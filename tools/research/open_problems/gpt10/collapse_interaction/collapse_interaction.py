"""GPT-10 Topic 8 -> T3 prototype: do two model-collapse accelerators interact SUPER-ADDITIVELY?

Lead (CPU-LLM Frontier, topic 'model collapse synthetic data'): two accelerators "jointly drive
model collapse, and their effects may compound." The single effects are published; the COMPOUNDING
(super-additivity) is the engine-flagged unverified piece (lead_status=needs_semantic_resolution).

Minimal model (fast, CPU): ground-truth = mixture of K 2-D Gaussians (some rare/tail modes).
Recursive training: each generation fit a K-component GMM (EM) to the current data, then generate
the next generation's data. Two accelerators, 2x2 factorial:
  A selection bias  (off/on): on = keep only synthetic samples with fitted density >= median
                               (mimics siloed/low-perplexity "keep the likely ones" selection)
  B finite sampling (off/on): on = small per-generation sample (M_small) vs off = M_big. Finite
                               sampling is Shumailov's canonical collapse driver; both regimes
                               replace (gamma=0). (v1 used real-fraction as B but it had ~0 main
                               effect in a well-specified GMM -> uninformative; see RESULT_v1.json.)
Collapse metric: # of true modes still covered (a mode is covered if >=1% of samples fall within
r of its center). Report modes_lost over G generations. Super-additivity test on modes_lost:
  interaction = dAB - (dA + dB)   where dX = lost(X) - lost(baseline, neither accelerator)
  >0 => super-additive (compounding); ~0 => additive; <0 => sub-additive.
Pre-stated kill: if bootstrap CI of `interaction` includes 0 -> NOT super-additive -> T1 (additive),
not T3.

CPU-only, UNVERIFIED_HYPOTHESIS. No real system claim.
"""
from __future__ import annotations
import json, time, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[5]
OUT = ROOT / "output" / "open_problems" / "gpt10" / "collapse_interaction"
OUT.mkdir(parents=True, exist_ok=True)

K = 8            # true modes
DIM = 2
M_BIG = 2000     # per-generation sample when B (finite-sampling) is OFF
M_SMALL = 250    # per-generation sample when B is ON (finite-sampling accelerator)
GEN = 15
SEEDS = list(range(40))
TRUE_SD = 0.30
MODE_R = 1.0     # coverage radius around a true center
COVER_FRAC = 0.01


def true_centers(rng):
    # ring of K modes + make 3 of them "rare" (lower prior mass) = tail structure
    ang = np.linspace(0, 2 * np.pi, K, endpoint=False)
    C = np.stack([6 * np.cos(ang), 6 * np.sin(ang)], 1)
    w = np.ones(K); w[:3] = 0.25            # 3 rare/tail modes
    w = w / w.sum()
    return C, w


def sample_true(rng, n, C, w):
    comp = rng.choice(K, size=n, p=w)
    return C[comp] + rng.normal(0, TRUE_SD, size=(n, DIM))


def gmm_fit(X, k, rng, iters=25):
    # light EM; init from random points
    n = len(X)
    mu = X[rng.choice(n, k, replace=False)].copy()
    sd = np.full((k, DIM), X.std(0).mean() + 1e-3)
    pi = np.full(k, 1.0 / k)
    for _ in range(iters):
        # E step: responsibilities (diagonal cov)
        diff = X[:, None, :] - mu[None, :, :]                      # n,k,d
        var = sd[None] ** 2 + 1e-6
        logp = -0.5 * (((diff ** 2) / var).sum(2) + np.log(2 * np.pi * var).sum(2)) + np.log(pi + 1e-12)
        logp -= logp.max(1, keepdims=True)
        r = np.exp(logp); r /= r.sum(1, keepdims=True) + 1e-12
        # M step
        Nk = r.sum(0) + 1e-9
        pi = Nk / n
        mu = (r[:, :, None] * X[:, None, :]).sum(0) / Nk[:, None]
        d2 = (r[:, :, None] * (X[:, None, :] - mu[None]) ** 2).sum(0) / Nk[:, None]
        sd = np.sqrt(d2 + 1e-4)
    return mu, sd, pi


def gmm_sample(mu, sd, pi, n, rng):
    comp = rng.choice(len(pi), size=n, p=pi / pi.sum())
    return mu[comp] + rng.normal(0, 1, size=(n, DIM)) * sd[comp]


def gmm_logdens(mu, sd, pi, X):
    diff = X[:, None, :] - mu[None]
    var = sd[None] ** 2 + 1e-6
    logp = -0.5 * (((diff ** 2) / var).sum(2) + np.log(2 * np.pi * var).sum(2)) + np.log(pi + 1e-12)
    m = logp.max(1, keepdims=True)
    return (m[:, 0] + np.log(np.exp(logp - m).sum(1) + 1e-12))


def modes_covered(X, C):
    cov = 0
    n = len(X)
    for c in C:
        d = np.sqrt(((X - c) ** 2).sum(1))
        if (d <= MODE_R).sum() >= COVER_FRAC * n:
            cov += 1
    return cov


def eff_modes(X, C):
    # continuous diversity: effective number of modes = exp(entropy of nearest-center assignment)
    d = np.sqrt(((X[:, None, :] - C[None]) ** 2).sum(2))      # n,K
    assign = d.argmin(1)
    counts = np.bincount(assign, minlength=len(C)).astype(float)
    p = counts / counts.sum()
    ent = -(p * np.log(p + 1e-12)).sum()
    return float(np.exp(ent))


def run(selection, small_sample, seed):
    rng = np.random.default_rng(seed)
    C, w = true_centers(rng)
    m = M_SMALL if small_sample else M_BIG      # B = finite sampling; both regimes replace (gamma=0)
    data = sample_true(rng, m, C, w)
    traj = []
    for g in range(GEN):
        mu, sd, pi = gmm_fit(data, K, rng)
        factor = 3 if selection else 1          # oversample if selecting
        syn = gmm_sample(mu, sd, pi, m * factor, rng)
        if selection:
            ld = gmm_logdens(mu, sd, pi, syn)
            keep = ld >= np.median(ld)          # keep high-likelihood half (siloed/low-perplexity)
            syn = syn[keep][:m]
            if len(syn) < m:                     # top up if short
                syn = np.concatenate([syn, gmm_sample(mu, sd, pi, m - len(syn), rng)])
        else:
            syn = syn[:m]
        traj.append({"cov": modes_covered(syn, C), "eff": eff_modes(syn, C)})
        data = syn                               # pure replacement
    return traj


def main():
    t0 = time.time()
    cells = {"neither": (False, False), "A_only": (True, False),
             "B_only": (False, True), "both": (True, True)}
    res = {"meta": dict(K=K, M_big=M_BIG, M_small=M_SMALL, GEN=GEN, seeds=SEEDS, true_sd=TRUE_SD,
                        mode_r=MODE_R, A="selection_bias", B="finite_sampling"), "runs": {}}
    # collapse per cell per seed = eff_modes(gen0) - eff_modes(genLast)  [continuous]
    lost = {c: [] for c in cells}
    lost_cov = {c: [] for c in cells}
    for c, (sel, low) in cells.items():
        res["runs"][c] = []
        for s in SEEDS:
            traj = run(sel, low, s)
            res["runs"][c].append(traj)
            lost[c].append(traj[0]["eff"] - traj[-1]["eff"])
            lost_cov[c].append(traj[0]["cov"] - traj[-1]["cov"])
        print(f"  {c}: mean eff_lost={np.mean(lost[c]):.2f}  modes_lost={np.mean(lost_cov[c]):.2f} (of {K})  ({time.time()-t0:.0f}s)")
    # interaction on modes_lost: dAB - (dA + dB), baseline=neither
    base = np.array(lost["neither"], float)
    dA = np.array(lost["A_only"], float) - base
    dB = np.array(lost["B_only"], float) - base
    dAB = np.array(lost["both"], float) - base
    inter = dAB - (dA + dB)
    # bootstrap CI of mean interaction
    rng = np.random.default_rng(0)
    boot = [inter[rng.integers(0, len(inter), len(inter))].mean() for _ in range(5000)]
    ci = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
    summary = dict(
        metric="eff_modes_lost (continuous; exp-entropy of nearest-center assignment)",
        mean_eff_lost={c: float(np.mean(lost[c])) for c in cells},
        mean_modes_lost_cov={c: float(np.mean(lost_cov[c])) for c in cells},
        dA=float(dA.mean()), dB=float(dB.mean()), dAB=float(dAB.mean()),
        additive_prediction=float(dA.mean() + dB.mean()),
        interaction_mean=float(inter.mean()), interaction_ci95=ci,
        super_additive=bool(ci[0] > 0), sub_additive=bool(ci[1] < 0),
        verdict=("super-additive (T3)" if ci[0] > 0 else
                 "sub-additive" if ci[1] < 0 else "additive/null (T1)"),
        n_seeds=len(SEEDS), runtime_s=round(time.time() - t0, 1))
    res["summary"] = summary
    (OUT / "RESULT.json").write_text(json.dumps(res, indent=1))
    print("\n=== INTERACTION (modes_lost) ===")
    print(f"  dA(selection)={dA.mean():.2f}  dB(low-real)={dB.mean():.2f}  "
          f"additive_pred={dA.mean()+dB.mean():.2f}  dAB(both)={dAB.mean():.2f}")
    print(f"  interaction = dAB-(dA+dB) = {inter.mean():.2f}  95%CI {ci}")
    print(f"  VERDICT: {summary['verdict']}")
    print("wrote", OUT / "RESULT.json")


if __name__ == "__main__":
    main()
