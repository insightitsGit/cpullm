"""VAE/MNIST HARDEN of the collapse-accelerator interaction (T3 prototype -> real net).

Re-run the 2x2 factorial (selection bias x finite sampling) from the GMM prototype on a real
generative model, reusing the Discovery #5 VAE/MNIST recursive-collapse harness.

  A selection bias  (off/on): on = when forming the next generation, keep only the lower-half
                               reconstruction-error (=VAE-"likely") synthetic samples.
  B finite sampling (off/on): on = small per-generation set (M_small) vs off (M_big). Replacement
                               regime (no fresh real data) in all cells, matching the prototype.

Collapse metric: effective digit modes = exp(entropy of frozen-classifier class distribution),
measured on KGEN generated samples; collapse = eff(gen0) - eff(genLast). Interaction =
dAB - (dA + dB), baseline = neither, bootstrap 95% CI.

Pre-registered (matches prototype): if saturation is real, interaction CI < 0 (combined ~ dominant
single accelerator). A super-additive result (CI > 0) would overturn the prototype. CPU-only,
UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, time, sys
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems" / "model_collapse"))
import vae_collapse as vc   # reuse VAE, train_vae, sample_vae, Clf, train_classifier, load_mnist, collapse_metrics

OUT = ROOT / "output" / "open_problems" / "gpt10" / "collapse_interaction"
DEV = "cpu"

M_BIG = 3000
M_SMALL = 600
GEN = 8
EPOCHS = 12
KGEN = 2000
SEEDS = [1, 2, 3, 4, 5, 6]


@torch.no_grad()
def recon_error(vae, imgs):
    x = torch.tensor(imgs, device=DEV)
    recon, mu, lv = vae(x)
    return F.binary_cross_entropy(recon, x, reduction="none").sum(1).cpu().numpy()


def eff_modes(metrics):
    return float(np.exp(metrics["entropy"]))   # entropy already over the 10 classes


def run(selection, small_sample, X, clf, seed):
    rng = np.random.default_rng(seed)
    m = M_SMALL if small_sample else M_BIG
    data = X[rng.choice(len(X), m, replace=False)]
    traj = []
    for g in range(GEN):
        vae = vc.train_vae(data, EPOCHS, seed * 100 + g)
        samp = vc.sample_vae(vae, KGEN, seed * 100 + g)
        traj.append(eff_modes(vc.collapse_metrics(clf, samp)))
        factor = 3 if selection else 1
        syn = vc.sample_vae(vae, m * factor, seed * 100 + g + 1)
        if selection:
            err = recon_error(vae, syn)
            keep = np.argsort(err)[: m]          # lowest reconstruction error = VAE-"likely"
            syn = syn[keep]
        else:
            syn = syn[:m]
        data = syn                                # pure replacement
    return traj


def main():
    t0 = time.time()
    X, y = vc.load_mnist()
    clf = vc.train_classifier(X, y)
    print(f"classifier ready ({time.time()-t0:.0f}s)", flush=True)
    cells = {"neither": (False, False), "A_only": (True, False),
             "B_only": (False, True), "both": (True, True)}
    res = {"meta": dict(M_big=M_BIG, M_small=M_SMALL, GEN=GEN, EPOCHS=EPOCHS, KGEN=KGEN,
                        seeds=SEEDS, A="selection_bias(low_recon_err)", B="finite_sampling",
                        metric="eff_modes=exp(entropy of frozen-clf classes)"), "runs": {}}
    lost = {c: [] for c in cells}
    for c, (sel, low) in cells.items():
        res["runs"][c] = []
        for s in SEEDS:
            traj = run(sel, low, X, clf, s)
            res["runs"][c].append(traj)
            lost[c].append(traj[0] - traj[-1])
            print(f"  {c} seed{s}: eff {traj[0]:.2f}->{traj[-1]:.2f}  lost={traj[0]-traj[-1]:.2f}  "
                  f"({time.time()-t0:.0f}s)", flush=True)
            (OUT / "VAE_HARDEN.json").write_text(json.dumps(res))
        print(f"  == {c}: mean eff_lost={np.mean(lost[c]):.2f}  ({time.time()-t0:.0f}s)", flush=True)
    base = np.array(lost["neither"], float)
    dA = np.array(lost["A_only"], float) - base
    dB = np.array(lost["B_only"], float) - base
    dAB = np.array(lost["both"], float) - base
    inter = dAB - (dA + dB)
    rng = np.random.default_rng(0)
    boot = [inter[rng.integers(0, len(inter), len(inter))].mean() for _ in range(5000)]
    ci = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
    res["summary"] = dict(
        mean_eff_lost={c: float(np.mean(lost[c])) for c in cells},
        dA=float(dA.mean()), dB=float(dB.mean()), dAB=float(dAB.mean()),
        additive_prediction=float(dA.mean() + dB.mean()),
        interaction_mean=float(inter.mean()), interaction_ci95=ci,
        verdict=("super-additive (overturns prototype)" if ci[0] > 0 else
                 "sub-additive (confirms prototype)" if ci[1] < 0 else "additive/null"),
        n_seeds=len(SEEDS), runtime_s=round(time.time() - t0, 1))
    (OUT / "VAE_HARDEN.json").write_text(json.dumps(res, indent=1))
    s = res["summary"]
    print("\n=== VAE/MNIST INTERACTION ===", flush=True)
    print(f"  dA={s['dA']:.2f} dB={s['dB']:.2f} additive_pred={s['additive_prediction']:.2f} "
          f"dAB={s['dAB']:.2f}", flush=True)
    print(f"  interaction={s['interaction_mean']:.2f} 95%CI {s['interaction_ci95']}", flush=True)
    print(f"  VERDICT: {s['verdict']}  ({s['runtime_s']}s)", flush=True)


if __name__ == "__main__":
    main()
