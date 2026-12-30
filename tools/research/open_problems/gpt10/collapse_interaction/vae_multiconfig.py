"""VAE/MNIST multi-config robustness for the collapse-accelerator interaction (reviewer Critical item:
"test multiple VAE seeds AND configurations").

Re-runs the same 2x2 factorial (A=replacement pressure gamma=0 vs GAMMA_ANCHOR; B=finite sampling
M_small vs M_big; MATCHED gen-0) from vae_interaction.py across THREE VAE capacities and MORE seeds,
and reports the sub-additivity verdict per config. Architecture is identical to the Disc#5 VAE
(784-H-Z-H-784) but H (hidden width) and Z (latent dim) are parameters here so the shared Disc#5 file
stays untouched. Reuses vc.load_mnist / vc.train_classifier / vc.collapse_metrics (all Z-independent).

Verdict per config: interaction = dAB - (dA+dB), baseline=neither, per-seed then 5000-draw bootstrap 95% CI.
CI<0 sub-additive (confirms); CI>0 super-additive (overturns); CI spans 0 additive/null.
CPU-only, UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, time, sys
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems" / "model_collapse"))
import vae_collapse as vc

OUT = ROOT / "output" / "open_problems" / "gpt10" / "collapse_interaction"
DEV = "cpu"

M_BIG = 4000
M_SMALL = 800
GEN = 7
EPOCHS = 16
KGEN = 2000
GAMMA_ANCHOR = 0.15
SEEDS = [1, 2, 3, 4, 5, 6, 7, 8]           # more seeds than the base harden (was 6)
CONFIGS = {                                 # (hidden width H, latent dim Z)
    "base":  (400, 20),                     # matches vae_interaction.py
    "small": (200, 10),                     # lower capacity (collapses more readily)
    "large": (400, 40),                     # higher capacity (more headroom)
}


class VAEp(nn.Module):
    """Parametrized copy of the Disc#5 VAE: 784-H-Z-H-784."""
    def __init__(self, H, Z):
        super().__init__()
        self.e1 = nn.Linear(784, H); self.emu = nn.Linear(H, Z); self.elv = nn.Linear(H, Z)
        self.d1 = nn.Linear(Z, H); self.d2 = nn.Linear(H, 784); self.Z = Z

    def enc(self, x):
        h = F.relu(self.e1(x)); return self.emu(h), self.elv(h)

    def dec(self, z):
        return torch.sigmoid(self.d2(F.relu(self.d1(z))))

    def forward(self, x):
        mu, lv = self.enc(x); z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv)
        return self.dec(z), mu, lv


def train_vae(data, epochs, seed, H, Z):
    torch.manual_seed(seed)
    vae = VAEp(H, Z).to(DEV); opt = torch.optim.Adam(vae.parameters(), lr=1e-3)
    X = torch.tensor(data, device=DEV); n = len(X); bs = 128
    for _ in range(epochs):
        perm = torch.randperm(n)
        for i in range(0, n, bs):
            xb = X[perm[i:i+bs]]
            recon, mu, lv = vae(xb)
            bce = F.binary_cross_entropy(recon, xb, reduction="sum")
            kl = -0.5 * torch.sum(1 + lv - mu.pow(2) - lv.exp())
            (((bce + kl) / len(xb))).backward()
            opt.step(); opt.zero_grad()
    return vae


@torch.no_grad()
def sample_vae(vae, k, seed):
    torch.manual_seed(seed + 777)
    z = torch.randn(k, vae.Z, device=DEV)
    return vae.dec(z).cpu().numpy()


def eff_modes(metrics):
    return float(np.exp(metrics["entropy"]))


def run(replace_pressure, small_sample, X, clf, seed, H, Z):
    rng = np.random.default_rng(seed)
    gamma = 0.0 if replace_pressure else GAMMA_ANCHOR
    m_next = M_SMALL if small_sample else M_BIG
    data = X[rng.choice(len(X), M_BIG, replace=False)]   # MATCHED gen-0
    traj = []
    for g in range(GEN):
        vae = train_vae(data, EPOCHS, seed * 100 + g, H, Z)
        samp = sample_vae(vae, KGEN, seed * 100 + g)
        traj.append(eff_modes(vc.collapse_metrics(clf, samp)))
        syn = sample_vae(vae, m_next, seed * 100 + g + 1)
        nr = int(round(gamma * m_next))
        if nr > 0:
            real = X[rng.choice(len(X), nr, replace=False)]
            data = np.concatenate([real, syn[: m_next - nr]])
        else:
            data = syn
    return traj


def interaction(metric, cells):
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
                verdict=("super-additive (overturns)" if ci[0] > 0 else
                         "sub-additive (confirms)" if ci[1] < 0 else "additive/null"))


def main():
    t0 = time.time()
    X, y = vc.load_mnist()
    clf = vc.train_classifier(X, y)
    print(f"classifier ready ({time.time()-t0:.0f}s)", flush=True)
    cells = {"neither": (False, False), "A_only": (True, False),
             "B_only": (False, True), "both": (True, True)}
    out = {"meta": dict(M_big=M_BIG, M_small=M_SMALL, GEN=GEN, EPOCHS=EPOCHS, KGEN=KGEN,
                        seeds=SEEDS, gamma_anchor=GAMMA_ANCHOR, matched_gen0=True,
                        configs=CONFIGS, A="replacement_pressure(gamma0)", B="finite_sampling",
                        metric="eff_modes=exp(entropy of frozen-clf classes)"), "configs": {}}
    for cfg, (H, Z) in CONFIGS.items():
        endp = {c: [] for c in cells}; aucl = {c: [] for c in cells}
        for c, (sel, low) in cells.items():
            for s in SEEDS:
                traj = run(sel, low, X, clf, s, H, Z)
                endp[c].append(traj[0] - traj[-1])
                aucl[c].append(traj[0] - float(np.mean(traj[1:])))
            print(f"  [{cfg} H{H} Z{Z}] {c}: endp={np.mean(endp[c]):.2f} "
                  f"aucloss={np.mean(aucl[c]):.2f} ({time.time()-t0:.0f}s)", flush=True)
        out["configs"][cfg] = dict(H=H, Z=Z,
                                   endpoint=interaction(endp, cells),
                                   aucloss=interaction(aucl, cells))
        (OUT / "VAE_MULTICONFIG.json").write_text(json.dumps(out, indent=1))
        s = out["configs"][cfg]["aucloss"]
        print(f"  == {cfg}: aucloss interaction={s['interaction_mean']:.2f} "
              f"CI{s['interaction_ci95']} -> {s['verdict']}", flush=True)
    out["summary_runtime_s"] = round(time.time() - t0, 1)
    out["n_seeds"] = len(SEEDS)
    (OUT / "VAE_MULTICONFIG.json").write_text(json.dumps(out, indent=1))
    print("\n=== MULTI-CONFIG SUMMARY (aucloss, primary) ===", flush=True)
    for cfg in CONFIGS:
        s = out["configs"][cfg]["aucloss"]
        print(f"  {cfg:6} H{out['configs'][cfg]['H']} Z{out['configs'][cfg]['Z']}: "
              f"interaction={s['interaction_mean']:+.2f} CI{tuple(round(x,2) for x in s['interaction_ci95'])}"
              f"  {s['verdict']}", flush=True)
    print(f"  (runtime {out['summary_runtime_s']}s, {len(SEEDS)} seeds x 3 configs x 4 cells)", flush=True)


if __name__ == "__main__":
    main()
