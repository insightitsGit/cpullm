"""T2 hardening: geometry-vs-domain routing in a genuine small TRANSFORMER MoE.

Replaces the toy regression MoE with a 1-layer transformer encoder whose FFN is a top-1 Mixture-of-
Experts. Tokens carry independent geometry (g) and domain (d) cues; per-token target y = <content, W_d>
depends ONLY on domain. We ask whether the real transformer ROUTER (operating on contextualized
hidden states) shows the same salience-greedy behaviour we found in the toy, and we bracket the task-
cost finding by expert capacity:
  expert_sees='full'    : experts read the full hidden (can privately recover the domain cue -> compensate)
  expert_sees='content' : experts read only the content subspace (routing must carry the domain -> costly)

Metrics (ground truth): NMI(expert choice; domain), NMI(expert choice; geometry),
geom_pref = MI_geometry - MI_domain, per-token task MSE (standardized; domain-blind ~ 1). CPU-only.
UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import math
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.set_num_threads(max(1, torch.get_num_threads()))


def make_task(G, D, cdim, seed):
    rng = np.random.default_rng(seed)
    gmu = rng.normal(0, 1, size=(G, G)).astype(np.float32)
    dmu = rng.normal(0, 1, size=(D, D)).astype(np.float32)
    W = rng.normal(0, 1, size=(D, cdim)).astype(np.float32)
    W /= np.linalg.norm(W, axis=1, keepdims=True)
    return gmu, dmu, W


def sample(gmu, dmu, W, sep_g, sep_d, cdim, B, L, rng):
    G, D = gmu.shape[0], dmu.shape[0]
    g = rng.integers(0, G, (B, L)); d = rng.integers(0, D, (B, L))
    geo = sep_g * gmu[g] + rng.normal(0, 1, size=(B, L, G)).astype(np.float32)
    dom = sep_d * dmu[d] + rng.normal(0, 1, size=(B, L, D)).astype(np.float32)
    c = rng.normal(0, 1, size=(B, L, cdim)).astype(np.float32)
    y = np.einsum("bld,bld->bl", c, W[d]).astype(np.float32)
    x = np.concatenate([geo, dom, c], -1).astype(np.float32)
    return (torch.tensor(x), torch.tensor(y), torch.tensor(g), torch.tensor(d))


class MoEFFN(nn.Module):
    def __init__(self, dmodel, E, edim, h=64):
        super().__init__()
        self.router = nn.Linear(dmodel, E)
        self.experts = nn.ModuleList([nn.Sequential(nn.Linear(edim, h), nn.GELU(), nn.Linear(h, dmodel))
                                      for _ in range(E)])
        self.E = E; self.edim = edim
    def forward(self, h):                                  # h: (B,L,dmodel)
        B, L, dm = h.shape
        flat = h.reshape(B * L, dm)
        probs = F.softmax(self.router(flat), -1)
        top = probs.argmax(-1)
        xe = flat[:, -self.edim:]                          # experts see only trailing edim dims
        outs = torch.stack([e(xe) for e in self.experts], -1)   # (BL, dmodel, E)
        y = outs.gather(2, top.view(-1, 1, 1).expand(-1, dm, 1)).squeeze(-1)
        return y.reshape(B, L, dm), probs, top


class TinyMoETransformer(nn.Module):
    def __init__(self, din, dmodel=64, heads=4, E=8, expert_content_dim=None):
        super().__init__()
        self.inp = nn.Linear(din, dmodel)
        self.attn = nn.MultiheadAttention(dmodel, heads, batch_first=True)
        self.ln1 = nn.LayerNorm(dmodel); self.ln2 = nn.LayerNorm(dmodel)
        edim = dmodel if expert_content_dim is None else expert_content_dim
        self.moe = MoEFFN(dmodel, E, edim)
        self.head = nn.Linear(dmodel, 1)
        self.expert_content_dim = expert_content_dim
    def forward(self, x):
        h = self.inp(x)
        a, _ = self.attn(self.ln1(h), self.ln1(h), self.ln1(h))
        h = h + a
        m, probs, top = self.moe(self.ln2(h))
        h = h + m
        return self.head(h).squeeze(-1), probs, top


def nmi(choice, label, E, L):
    c = np.asarray(choice); l = np.asarray(label)
    j = np.zeros((E, L))
    for a, b in zip(c, l): j[a, b] += 1
    j /= j.sum()
    pe = j.sum(1, keepdims=True); pl = j.sum(0, keepdims=True)
    mi = np.nansum(j * np.log(j / (pe @ pl + 1e-12) + 1e-12))
    Hl = -np.nansum(pl * np.log(pl + 1e-12))
    return float(mi / (Hl + 1e-12))


def aux_loss(probs, top, E):
    f = torch.bincount(top, minlength=E).float() / probs.shape[0]
    return E * torch.sum(f * probs.mean(0))


def run(sep_g, sep_d, balance, seed, expert_sees="content",
        G=4, D=4, cdim=8, E=8, dmodel=64, B=64, L=16, steps=2000, lr=2e-3, aux=0.001):
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    gmu, dmu, W = make_task(G, D, cdim, seed)
    din = G + D + cdim
    ecd = cdim if expert_sees == "content" else None
    model = TinyMoETransformer(din, dmodel, E=E, expert_content_dim=ecd)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    lam = aux if balance else 0.0
    for s in range(steps):
        x, y, g, d = sample(gmu, dmu, W, sep_g, sep_d, cdim, B, L, rng)
        yh, probs, top = model(x)
        loss = F.mse_loss(yh, y) + lam * aux_loss(probs, top, E)
        opt.zero_grad(); loss.backward(); opt.step()
    xe, ye, ge, de = sample(gmu, dmu, W, sep_g, sep_d, cdim, 128, L, rng)
    with torch.no_grad():
        yh, probs, top = model(xe)
    return dict(sep_g=sep_g, sep_d=sep_d, balance=balance, seed=seed, expert_sees=expert_sees,
                MI_domain=nmi(top.numpy(), de.reshape(-1).numpy(), E, D),
                MI_geometry=nmi(top.numpy(), ge.reshape(-1).numpy(), E, G),
                task_mse=float(((yh - ye) ** 2).mean()))


if __name__ == "__main__":
    print("TRANSFORMER MoE pilot (seed 0). Target depends only on domain; geometry salient but useless.")
    for es in ("content", "full"):
        print(f"--- experts see {es} ---")
        for sg in (0.5, 1.0, 2.0, 4.0):
            r = run(sg, 1.0, False, 0, expert_sees=es, steps=1500)
            print(f"  sep_g={sg}: MI_dom={r['MI_domain']:.3f} MI_geo={r['MI_geometry']:.3f} "
                  f"pref={r['MI_geometry']-r['MI_domain']:+.3f} mse={r['task_mse']:.3f}")
