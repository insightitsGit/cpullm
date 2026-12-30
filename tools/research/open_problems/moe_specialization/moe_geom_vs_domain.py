"""MoE discovery (pivoted): does routing track input GEOMETRY or task-relevant DOMAIN?

Tests the contested 2026 claim "MoE routing reflects geometry, not domain expertise" in a CPU-decisive
toy where geometry and domain are DISSOCIATED and both are ground-truth known.

Each token has an independent geometry cluster g and domain d. The input x carries BOTH:
  - a geometry block (reveals g, separation sep_g)   -- salient, but USELESS for the task
  - a domain block   (reveals d, separation sep_d)   -- subtler, but determines the target
  - a shared content block c
The target y = <c, W_d> depends ONLY on the domain d. So task-optimal routing is BY DOMAIN (each
domain -> an expert that learns W_d); routing by geometry g cannot reduce task loss.

Question: when geometry is more salient than the domain cue (sep_g > sep_d), does the router route by
the salient-but-useless geometry or the task-relevant domain? And does load-balancing push routing
further toward geometry (a specialization failure)?

Metrics (ground truth): MI_domain = NMI(expert; d), MI_geometry = NMI(expert; g), task MSE
(standardized; a domain-blind predictor scores ~1). CPU-only, UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

DEV = "cpu"


def make_task(G, D, cdim, seed):
    rng = np.random.default_rng(seed)
    gmu = rng.normal(0, 1, size=(G, G)).astype(np.float32)   # geometry block centers (G dims)
    dmu = rng.normal(0, 1, size=(D, D)).astype(np.float32)   # domain block centers (D dims)
    W = rng.normal(0, 1, size=(D, cdim)).astype(np.float32)
    W /= np.linalg.norm(W, axis=1, keepdims=True)            # unit -> target var ~ 1
    return gmu, dmu, W


def sample(gmu, dmu, W, sep_g, sep_d, cdim, n, rng):
    G, D = gmu.shape[0], dmu.shape[0]
    g = rng.integers(0, G, n); d = rng.integers(0, D, n)      # independent (dissociated)
    geo = sep_g * gmu[g] + rng.normal(0, 1, size=(n, G)).astype(np.float32)
    dom = sep_d * dmu[d] + rng.normal(0, 1, size=(n, D)).astype(np.float32)
    c = rng.normal(0, 1, size=(n, cdim)).astype(np.float32)
    y = np.einsum("nd,nd->n", c, W[d]).astype(np.float32)     # depends ONLY on domain
    x = np.concatenate([geo, dom, c], axis=1).astype(np.float32)
    return torch.tensor(x), torch.tensor(y), torch.tensor(g), torch.tensor(d)


class Expert(nn.Module):
    def __init__(self, din, h=32):
        super().__init__(); self.net = nn.Sequential(nn.Linear(din, h), nn.ReLU(), nn.Linear(h, 1))
    def forward(self, x): return self.net(x).squeeze(-1)


class MoE(nn.Module):
    """Router sees the full input (can route by geometry or domain cue). Experts see only `edim`
    trailing dims (the content block) when expert_content_only -> an expert that receives mixed
    domains CANNOT read the domain cue to compensate, so routing-by-geometry becomes task-costly."""
    def __init__(self, din, E, edim, h=32):
        super().__init__()
        self.router = nn.Linear(din, E)
        self.experts = nn.ModuleList([Expert(edim, h) for _ in range(E)])
        self.E = E; self.edim = edim
    def forward(self, x):
        probs = F.softmax(self.router(x), -1)
        top = probs.argmax(-1)
        xe = x[:, -self.edim:]                      # experts see only the content block
        outs = torch.stack([e(xe) for e in self.experts], -1)
        yhat = outs.gather(1, top.unsqueeze(1)).squeeze(1)
        return yhat, probs, top


def aux_loss(probs, top, E):
    f = torch.bincount(top, minlength=E).float() / probs.shape[0]
    return E * torch.sum(f * probs.mean(0))


def nmi(choice, label, E, L):
    c = np.asarray(choice); l = np.asarray(label)
    j = np.zeros((E, L))
    for a, b in zip(c, l): j[a, b] += 1
    j /= j.sum()
    pe = j.sum(1, keepdims=True); pl = j.sum(0, keepdims=True)
    mi = np.nansum(j * np.log(j / (pe @ pl + 1e-12) + 1e-12))
    Hl = -np.nansum(pl * np.log(pl + 1e-12))
    return float(mi / (Hl + 1e-12))


def run(sep_g, sep_d, balance, seed, G=4, D=4, cdim=8, E=8, steps=2500, lr=2e-3, aux=0.001):
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    gmu, dmu, W = make_task(G, D, cdim, seed)
    din = G + D + cdim
    model = MoE(din, E, edim=cdim); opt = torch.optim.Adam(model.parameters(), lr=lr)
    lam = aux if balance else 0.0
    for s in range(steps):
        x, y, g, d = sample(gmu, dmu, W, sep_g, sep_d, cdim, 512, rng)
        yhat, probs, top = model(x)
        loss = F.mse_loss(yhat, y) + lam * aux_loss(probs, top, E)
        opt.zero_grad(); loss.backward(); opt.step()
    xe, ye, ge, de = sample(gmu, dmu, W, sep_g, sep_d, cdim, 4000, rng)
    with torch.no_grad():
        yh, pr, tp = model(xe)
    return dict(sep_g=sep_g, sep_d=sep_d, balance=balance, seed=seed,
                MI_domain=nmi(tp.numpy(), de.numpy(), E, D),
                MI_geometry=nmi(tp.numpy(), ge.numpy(), E, G),
                task_mse=float(((yh - ye) ** 2).mean()))


if __name__ == "__main__":
    print("Dissociation pilot (seed 0). Target depends ONLY on domain; geometry is salient but useless.")
    print("sweep geometry salience sep_g at fixed sep_d=1.0, balancing OFF:")
    for sg in (0.5, 1.0, 2.0, 4.0):
        r = run(sg, 1.0, False, 0)
        print(f"  sep_g={sg:>3}: MI_domain={r['MI_domain']:.3f} MI_geometry={r['MI_geometry']:.3f} "
              f"task_mse={r['task_mse']:.3f}")
    print("2x2 salience-regime x balancing (sep_d=1.0):")
    for sg, name in ((1.0, "geo=dom"), (4.0, "geo>>dom")):
        for bal in (False, True):
            r = run(sg, 1.0, bal, 0)
            print(f"  {name} bal={int(bal)}: MI_domain={r['MI_domain']:.3f} "
                  f"MI_geometry={r['MI_geometry']:.3f} task_mse={r['task_mse']:.3f}")
