"""MoE discovery prototype: does load-balancing pressure trade off against expert specialization,
and is the tradeoff INTERACTION-shaped (worse under domain imbalance)?

CPU-decisive design: toy MoE on synthetic data with KNOWN planted domains, so "specialization" is
measured unambiguously as normalized mutual information between the expert a token is routed to and
its TRUE domain. Factorial: balancing aux-loss (off/on) x domain imbalance (balanced/skewed).

Hypothesis (pre-registered): balancing and true domain structure conflict specifically under imbalance
(uniform-load pressure fights a dedicated expert for a rare domain). So balancing reduces domain-
specialization MORE under imbalance -> antagonistic interaction; it should also hurt RARE-domain accuracy.
Falsifiers: balancing hurts specialization equally regardless of imbalance (no interaction), or routing
never tracks domain at all (pure geometry; S~0 everywhere). CPU-only, UNVERIFIED_HYPOTHESIS.
"""
from __future__ import annotations
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

DEV = "cpu"


def make_domains(K, d, seed):
    """K domains: each a Gaussian cluster (distinct mean -> domain identifiable from x) with its own
    target linear rule. Targets are standardized per domain to unit variance (so MSE is interpretable:
    a domain-blind constant predictor scores ~1.0) and zero mean."""
    rng = np.random.default_rng(seed)
    means = rng.normal(0, 3.0, size=(K, d)).astype(np.float32)        # cluster centers (geometry)
    W = rng.normal(0, 1.0, size=(K, d)).astype(np.float32)
    W /= np.linalg.norm(W, axis=1, keepdims=True)                     # unit-norm -> Var(noise term)=1
    bias = np.einsum("kd,kd->k", means, W).astype(np.float32)         # subtract domain mean of y
    return means, W, bias


def sample_batch(means, Wtgt, bias, freqs, n, rng):
    K, d = means.shape
    dom = rng.choice(K, size=n, p=freqs)
    x = means[dom] + rng.normal(0, 1.0, size=(n, d)).astype(np.float32)   # cluster + noise
    y = (np.einsum("nd,nd->n", x, Wtgt[dom]) - bias[dom]).astype(np.float32)   # standardized ~N(0,1)
    return torch.tensor(x), torch.tensor(y), torch.tensor(dom)


class Expert(nn.Module):
    def __init__(self, d, h=32):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, h), nn.ReLU(), nn.Linear(h, 1))

    def forward(self, x): return self.net(x).squeeze(-1)


class MoE(nn.Module):
    def __init__(self, d, E, h=32):
        super().__init__()
        self.router = nn.Linear(d, E)
        self.experts = nn.ModuleList([Expert(d, h) for _ in range(E)])
        self.E = E

    def forward(self, x):
        logits = self.router(x)                       # (n, E)
        probs = F.softmax(logits, dim=-1)
        top = probs.argmax(-1)                         # top-1 routing (hard) for the prediction
        outs = torch.stack([e(x) for e in self.experts], dim=-1)   # (n, E)
        yhat = outs.gather(1, top.unsqueeze(1)).squeeze(1)
        return yhat, probs, top


def switch_aux_loss(probs, top, E):
    """Switch-style load-balancing aux loss: E * sum_i f_i * P_i, where f_i = fraction routed to expert
    i (hard), P_i = mean router prob for i. Minimized when load is uniform."""
    n = probs.shape[0]
    f = torch.bincount(top, minlength=E).float() / n
    P = probs.mean(0)
    return E * torch.sum(f * P)


def norm_mi(expert_choice, domain, E, K):
    """Normalized mutual information I(expert; domain)/H(domain) in [0,1]: 1 = perfect domain
    specialization, 0 = routing independent of domain."""
    ec = np.asarray(expert_choice); dm = np.asarray(domain)
    joint = np.zeros((E, K))
    for e, k in zip(ec, dm):
        joint[e, k] += 1
    joint /= joint.sum()
    pe = joint.sum(1, keepdims=True); pk = joint.sum(0, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        mi = np.nansum(joint * np.log(joint / (pe @ pk + 1e-12) + 1e-12))
    Hk = -np.nansum(pk * np.log(pk + 1e-12))
    return float(mi / (Hk + 1e-12))


def run(balance, imbalance, seed, K=8, E=8, d=16, steps=2000, lr=2e-3, aux=0.01):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    means, Wtgt, bias = make_domains(K, d, seed)
    if imbalance:
        w = 1.0 / (1.0 + np.arange(K))          # Zipf-like: domain 0 common, later ones rare
    else:
        w = np.ones(K)
    freqs = (w / w.sum()).astype(np.float64)
    model = MoE(d, E)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    lam = aux if balance else 0.0
    for s in range(steps):
        x, y, dom = sample_batch(means, Wtgt, bias, freqs, 512, rng)
        yhat, probs, top = model(x)
        task = F.mse_loss(yhat, y)
        loss = task + lam * switch_aux_loss(probs, top, E)
        opt.zero_grad(); loss.backward(); opt.step()
    # evaluate on a fresh balanced probe (so rare domains are measured fairly)
    xe, ye, dome = sample_batch(means, Wtgt, bias, np.ones(K) / K, 4000, rng)
    with torch.no_grad():
        yh, pr, tp = model(xe)
    S = norm_mi(tp.numpy(), dome.numpy(), E, K)
    # per-domain MSE (rare-domain performance)
    err = ((yh - ye) ** 2).numpy()
    dom_mse = {int(k): float(err[dome.numpy() == k].mean()) for k in range(K)}
    rare = np.argsort(freqs)[:K // 2]                   # rarer half of domains
    common = np.argsort(freqs)[K // 2:]
    load = torch.bincount(tp, minlength=E).float().numpy() / len(tp)
    cv = float(load.std() / (load.mean() + 1e-12))      # load imbalance (0 = perfectly balanced)
    return dict(balance=balance, imbalance=imbalance, seed=seed,
                S=S, task_mse=float(((yh - ye) ** 2).mean()),
                rare_mse=float(np.mean([dom_mse[int(k)] for k in rare])),
                common_mse=float(np.mean([dom_mse[int(k)] for k in common])),
                load_cv=cv)


if __name__ == "__main__":
    # quick pilot: one seed, all four cells
    for bal in (False, True):
        for imb in (False, True):
            r = run(bal, imb, seed=0, steps=1500)
            print(f"bal={int(bal)} imb={int(imb)}: S={r['S']:.3f} load_cv={r['load_cv']:.2f} "
                  f"rare_mse={r['rare_mse']:.2f} common_mse={r['common_mse']:.2f} task={r['task_mse']:.2f}")
