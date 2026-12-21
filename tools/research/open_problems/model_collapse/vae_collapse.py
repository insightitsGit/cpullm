"""Discovery #5 EMPIRICAL — reproduce the model-collapse knife-edge on a real generative model (VAE/MNIST).

Train a small VAE on MNIST, then iteratively retrain it on its OWN generated samples under three data
regimes (replace / fixed fresh-real fraction gamma / accumulate). Collapse is measured by a frozen
digit classifier: the entropy of the generated class distribution (mode diversity; max = ln10 = 2.303)
and pixel-level diversity. If the Gaussian-toy finding is real, replacement should lose digit modes
(entropy falls) while any gamma>0, and accumulation, should preserve them.

CPU-only; not a claim about any deployed system. UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import json, time, sys
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.set_num_threads(4)
ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
SCRATCH = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")
DEV = "cpu"

M = 5000          # dataset size per generation
GEN = 12          # generations
KGEN = 2000       # samples drawn to measure collapse
VAE_EPOCHS = 20   # calibrated so generation-0 samples span all 10 digit modes (entropy ~2.2, max ln10=2.303)
Z = 20


def load_mnist():
    X = np.load(SCRATCH / "mnist_X.npy").astype(np.float32) / 255.0
    y = np.load(SCRATCH / "mnist_y.npy").astype(np.int64)
    X = X.reshape(len(X), -1)
    return X, y


class VAE(nn.Module):
    def __init__(self):
        super().__init__()
        self.e1 = nn.Linear(784, 400); self.emu = nn.Linear(400, Z); self.elv = nn.Linear(400, Z)
        self.d1 = nn.Linear(Z, 400); self.d2 = nn.Linear(400, 784)

    def enc(self, x):
        h = F.relu(self.e1(x)); return self.emu(h), self.elv(h)

    def dec(self, z):
        return torch.sigmoid(self.d2(F.relu(self.d1(z))))

    def forward(self, x):
        mu, lv = self.enc(x); z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv)
        return self.dec(z), mu, lv


def train_vae(data, epochs, seed):
    torch.manual_seed(seed)
    vae = VAE().to(DEV); opt = torch.optim.Adam(vae.parameters(), lr=1e-3)
    X = torch.tensor(data, device=DEV)
    n = len(X); bs = 128
    for ep in range(epochs):
        perm = torch.randperm(n)
        for i in range(0, n, bs):
            xb = X[perm[i:i+bs]]
            recon, mu, lv = vae(xb)
            bce = F.binary_cross_entropy(recon, xb, reduction="sum")
            kl = -0.5 * torch.sum(1 + lv - mu.pow(2) - lv.exp())
            loss = (bce + kl) / len(xb)
            opt.zero_grad(); loss.backward(); opt.step()
    return vae


@torch.no_grad()
def sample_vae(vae, k, seed):
    torch.manual_seed(seed + 777)
    z = torch.randn(k, Z, device=DEV)
    return vae.dec(z).cpu().numpy()


class Clf(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(784, 256), nn.ReLU(), nn.Linear(256, 128), nn.ReLU(), nn.Linear(128, 10))

    def forward(self, x): return self.net(x)


def train_classifier(X, y):
    p = SCRATCH / "mnist_clf.pt"
    clf = Clf().to(DEV)
    if p.exists():
        clf.load_state_dict(torch.load(p)); clf.eval(); return clf
    torch.manual_seed(0)
    opt = torch.optim.Adam(clf.parameters(), lr=1e-3)
    Xt = torch.tensor(X[:20000], device=DEV); yt = torch.tensor(y[:20000], device=DEV)
    for ep in range(4):
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), 128):
            idx = perm[i:i+128]
            loss = F.cross_entropy(clf(Xt[idx]), yt[idx])
            opt.zero_grad(); loss.backward(); opt.step()
    clf.eval(); torch.save(clf.state_dict(), p); return clf


@torch.no_grad()
def collapse_metrics(clf, imgs):
    x = torch.tensor(imgs, device=DEV)
    probs = F.softmax(clf(x), 1)
    pred = probs.argmax(1).cpu().numpy()
    counts = np.bincount(pred, minlength=10).astype(float); dist = counts / counts.sum()
    entropy = float(-(dist * np.log(dist + 1e-12)).sum())        # mode diversity (max ln10=2.303)
    n_modes = int((counts >= 0.01 * counts.sum()).sum())          # digits with >=1% mass
    conf = float(probs.max(1).values.mean())                      # mean confidence
    pix_var = float(np.mean(np.var(imgs, axis=0)))                # pixel diversity
    return dict(entropy=entropy, n_modes=n_modes, conf=conf, pix_var=pix_var, dist=dist.tolist())


def run_protocol(protocol, gamma, X, clf, seed):
    rng = np.random.default_rng(seed)
    real_pool = X[rng.choice(len(X), M, replace=False)]           # initial real set
    accum = [real_pool.copy()]
    data = real_pool
    traj = []
    for g in range(GEN):
        vae = train_vae(data, VAE_EPOCHS, seed * 100 + g)
        samp = sample_vae(vae, KGEN, seed * 100 + g)
        traj.append(collapse_metrics(clf, samp))
        # build next generation's training data
        syn_full = sample_vae(vae, M, seed * 100 + g + 1)
        if protocol == "replace":
            data = syn_full
        elif protocol == "fixed_frac":
            nr = int(round(gamma * M))
            real = X[rng.choice(len(X), nr, replace=False)]
            data = np.concatenate([real, syn_full[:M - nr]])
        elif protocol == "accumulate":
            accum.append(syn_full)
            pool = np.concatenate(accum)
            idx = rng.choice(len(pool), M, replace=False)          # bounded train size; real anchor always in pool
            data = pool[idx]
    return traj


def main():
    t0 = time.time()
    X, y = load_mnist()
    clf = train_classifier(X, y)
    print(f"classifier ready ({time.time()-t0:.0f}s)")
    protocols = [("replace", None), ("fixed_frac", 0.02), ("fixed_frac", 0.1), ("accumulate", None)]
    seeds = [1, 2, 3]
    res = {"meta": dict(M=M, GEN=GEN, KGEN=KGEN, VAE_EPOCHS=VAE_EPOCHS, Z=Z, seeds=seeds,
                        max_entropy=float(np.log(10))), "runs": {}}
    for proto, gamma in protocols:
        key = f"{proto}" + (f"|g={gamma}" if gamma is not None else "")
        res["runs"][key] = []
        for s in seeds:
            traj = run_protocol(proto, gamma, X, clf, s)
            res["runs"][key].append(traj)
            ent0, entF = traj[0]["entropy"], traj[-1]["entropy"]
            print(f"  {key} seed{s}: entropy {ent0:.2f}->{entF:.2f}  n_modes {traj[0]['n_modes']}->{traj[-1]['n_modes']}  "
                  f"pix_var {traj[0]['pix_var']:.4f}->{traj[-1]['pix_var']:.4f}  ({time.time()-t0:.0f}s)")
            (OUT / "VAE_COLLAPSE.json").write_text(json.dumps(res))
    res["runtime_s"] = time.time() - t0
    (OUT / "VAE_COLLAPSE.json").write_text(json.dumps(res))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
