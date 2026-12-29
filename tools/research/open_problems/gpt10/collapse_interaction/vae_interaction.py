"""VAE/MNIST HARDEN of the collapse-accelerator interaction (T3 prototype -> real net).

Re-run the 2x2 factorial (selection bias x finite sampling) from the GMM prototype on a real
generative model, reusing the Discovery #5 VAE/MNIST recursive-collapse harness.

  A replacement pressure (off/on): on = gamma=0 (replace); off = gamma=GAMMA_ANCHOR fresh-real each
                               generation. (Canonical VAE collapse driver, Disc#5.)
  B finite sampling      (off/on): on = small per-generation set (M_small); off = M_big.

Design notes (why this differs from the GMM prototype's selection x finite-sampling pair):
 - MATCHED gen-0: ALL cells train generation 0 on the SAME M_big real sample, so every cell starts
   from the same diversity; accelerators act only from gen 1. (Removes the finite-sampling gen-0
   confound: a small-M VAE starts already undersampled.)
 - The prototype's "selection bias (keep low-reconstruction-error samples)" does NOT transfer: in a
   VAE those are the clean digit prototypes, so that filter PRESERVES modes (wrong sign). We instead
   cross the two accelerators that are genuine collapse drivers in a VAE with the correct sign:
   replacement pressure and finite sampling. This tests whether the saturation thesis GENERALIZES
   across model classes and accelerator pairs, not whether the identical pair reproduces.
 - GAMMA_ANCHOR is set so the no-accelerator baseline stays stable (headroom to measure).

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

M_BIG = 4000
M_SMALL = 800
GEN = 7
EPOCHS = 16
KGEN = 2000
GAMMA_ANCHOR = 0.15   # fresh-real anchor when replacement-pressure is OFF (keeps baseline stable)
SEEDS = [1, 2, 3, 4, 5, 6]


@torch.no_grad()
def recon_error(vae, imgs):
    x = torch.tensor(imgs, device=DEV)
    recon, mu, lv = vae(x)
    return F.binary_cross_entropy(recon, x, reduction="none").sum(1).cpu().numpy()


def eff_modes(metrics):
    return float(np.exp(metrics["entropy"]))   # entropy already over the 10 classes


def run(replace_pressure, small_sample, X, clf, seed):
    rng = np.random.default_rng(seed)
    gamma = 0.0 if replace_pressure else GAMMA_ANCHOR
    m_next = M_SMALL if small_sample else M_BIG     # per-generation size from gen 1
    data = X[rng.choice(len(X), M_BIG, replace=False)]   # MATCHED gen-0: all cells start identical
    traj = []
    for g in range(GEN):
        vae = vc.train_vae(data, EPOCHS, seed * 100 + g)
        samp = vc.sample_vae(vae, KGEN, seed * 100 + g)
        traj.append(eff_modes(vc.collapse_metrics(clf, samp)))
        syn = vc.sample_vae(vae, m_next, seed * 100 + g + 1)
        nr = int(round(gamma * m_next))             # fresh-real anchor
        if nr > 0:
            real = X[rng.choice(len(X), nr, replace=False)]
            data = np.concatenate([real, syn[: m_next - nr]])
        else:
            data = syn                               # replacement pressure on
    return traj


def main():
    t0 = time.time()
    X, y = vc.load_mnist()
    clf = vc.train_classifier(X, y)
    print(f"classifier ready ({time.time()-t0:.0f}s)", flush=True)
    cells = {"neither": (False, False), "A_only": (True, False),
             "B_only": (False, True), "both": (True, True)}
    res = {"meta": dict(M_big=M_BIG, M_small=M_SMALL, GEN=GEN, EPOCHS=EPOCHS, KGEN=KGEN,
                        seeds=SEEDS, gamma_anchor=GAMMA_ANCHOR, matched_gen0=True,
                        A="replacement_pressure(gamma0)", B="finite_sampling",
                        metric="eff_modes=exp(entropy of frozen-clf classes)"), "runs": {}}
    # two collapse metrics per cell per seed:
    #   endpoint = eff(gen0) - eff(genLast)   [floor-bounded once a cell fully collapses]
    #   aucloss  = eff(gen0) - mean(eff over gens 1..end)   [trajectory/rate; floor-robust]
    endp = {c: [] for c in cells}
    aucl = {c: [] for c in cells}
    for c, (sel, low) in cells.items():
        res["runs"][c] = []
        for s in SEEDS:
            traj = run(sel, low, X, clf, s)
            res["runs"][c].append(traj)
            endp[c].append(traj[0] - traj[-1])
            aucl[c].append(traj[0] - float(np.mean(traj[1:])))
            print(f"  {c} seed{s}: eff {traj[0]:.2f}->{traj[-1]:.2f}  endp={endp[c][-1]:.2f} "
                  f"aucloss={aucl[c][-1]:.2f}  ({time.time()-t0:.0f}s)", flush=True)
            (OUT / "VAE_HARDEN.json").write_text(json.dumps(res))
        print(f"  == {c}: endp={np.mean(endp[c]):.2f} aucloss={np.mean(aucl[c]):.2f}  "
              f"({time.time()-t0:.0f}s)", flush=True)

    def interaction(metric):
        base = np.array(metric["neither"], float)
        dA = np.array(metric["A_only"], float) - base
        dB = np.array(metric["B_only"], float) - base
        dAB = np.array(metric["both"], float) - base
        inter = dAB - (dA + dB)
        rng = np.random.default_rng(0)
        boot = [inter[rng.integers(0, len(inter), len(inter))].mean() for _ in range(5000)]
        ci = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
        return dict(means={c: float(np.mean(metric[c])) for c in cells},
                    dA=float(dA.mean()), dB=float(dB.mean()), dAB=float(dAB.mean()),
                    additive_prediction=float(dA.mean() + dB.mean()),
                    interaction_mean=float(inter.mean()), interaction_ci95=ci,
                    verdict=("super-additive (overturns prototype)" if ci[0] > 0 else
                             "sub-additive (confirms prototype)" if ci[1] < 0 else "additive/null"))

    res["summary"] = dict(
        primary="aucloss (trajectory; floor-robust)",
        endpoint=interaction(endp), aucloss=interaction(aucl),
        n_seeds=len(SEEDS), runtime_s=round(time.time() - t0, 1))
    (OUT / "VAE_HARDEN.json").write_text(json.dumps(res, indent=1))
    for name in ("endpoint", "aucloss"):
        s = res["summary"][name]
        print(f"\n=== VAE/MNIST INTERACTION [{name}] ===", flush=True)
        print(f"  dA={s['dA']:.2f} dB={s['dB']:.2f} additive_pred={s['additive_prediction']:.2f} "
              f"dAB={s['dAB']:.2f}", flush=True)
        print(f"  interaction={s['interaction_mean']:.2f} 95%CI {s['interaction_ci95']}  "
              f"VERDICT: {s['verdict']}", flush=True)
    print(f"  (runtime {res['summary']['runtime_s']}s)", flush=True)


if __name__ == "__main__":
    main()
