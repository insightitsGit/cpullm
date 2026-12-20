"""Superposition double-edge: does feature sparsity jointly drive training dynamics AND
adversarial vulnerability, with superposition as the shared mediator?

Canonical Elhage et al. (2022) toy model of superposition:
  x in R^n : feature i present w.p. (1-S), value ~ U(0,1); importance I_i = decay^i
  model    : h = W x  (W is [m,n], m<n);  x_hat = ReLU(W^T h + b)   (tied weights)
  loss     : weighted MSE  sum_i I_i (x_i - x_hat_i)^2

For each (sparsity S, seed) we train to convergence and measure, on the SAME model:
  (1) superposition degree  -- normalized off-diagonal interference of the Gram W^T W,
      and features-per-hidden-dim (represented features / m);
  (2) training dynamics      -- speed (steps to 95% of total loss reduction) and
      abruptness (largest windowed fractional drop) + a power-law exponent;
  (3) adversarial vulnerability -- fixed-norm one-step (FGM, L2) reconstruction-loss
      increase, and mean input-gradient norm (local sensitivity).

Then (in analyze.py) we test the mediation: is the abruptness<->vulnerability association
explained by the superposition metric?

CPU only, deterministic per seed. No external I/O.
"""
from __future__ import annotations
import json, math, sys, time
from pathlib import Path
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
torch.set_num_threads(4)

N_FEATURES = 40
M_HIDDEN = 10
IMPORTANCE_DECAY = 0.9
STEPS = 6000
BATCH = 1024
LR = 1e-3
EPS_ADV = 0.1          # L2 perturbation budget for the adversarial probe
REPR_THRESH = 0.5      # a feature is "represented" if ||W_i||^2 exceeds this


def make_batch(n, sparsity, importance, g, device):
    present = (torch.rand(n[0], n[1], generator=g, device=device) > sparsity).float()
    vals = torch.rand(n[0], n[1], generator=g, device=device)
    return present * vals


class ToyModel(torch.nn.Module):
    def __init__(self, n, m, seed):
        super().__init__()
        gg = torch.Generator().manual_seed(seed)
        self.W = torch.nn.Parameter(torch.empty(m, n).normal_(0, 1.0 / math.sqrt(n), generator=gg))
        self.b = torch.nn.Parameter(torch.zeros(n))

    def forward(self, x):
        h = x @ self.W.T
        return torch.relu(h @ self.W + self.b)


def loss_fn(x_hat, x, importance):
    return (importance * (x - x_hat) ** 2).sum(dim=1).mean()


def superposition_metrics(W):
    # W: [m, n]; columns W_i (length m) are per-feature embedding vectors.
    Wc = W.detach().T                      # [n, m]
    norms2 = (Wc ** 2).sum(dim=1)          # ||W_i||^2
    G = Wc @ Wc.T                           # [n, n] Gram
    off = G - torch.diag(torch.diag(G))
    # normalized interference: off-diagonal energy relative to self-energy
    interference = float((off ** 2).sum() / (norms2 ** 2).sum().clamp_min(1e-9))
    represented = int((norms2 > REPR_THRESH).sum())
    fpd = represented / W.shape[0]          # features per hidden dimension
    return interference, fpd, represented


def power_law_exponent(losses, l_inf):
    # fit log(L_t - L_inf) ~ -alpha log t over the descent region
    t = np.arange(1, len(losses) + 1)
    y = np.asarray(losses) - l_inf
    mask = y > 1e-6
    if mask.sum() < 20:
        return None
    lt, ly = np.log(t[mask]), np.log(y[mask])
    a = np.polyfit(lt, ly, 1)[0]
    return float(-a)


def train_once(sparsity, seed):
    device = "cpu"
    g = torch.Generator().manual_seed(1000 + seed)
    importance = torch.tensor([IMPORTANCE_DECAY ** i for i in range(N_FEATURES)])
    model = ToyModel(N_FEATURES, M_HIDDEN, seed)
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    losses = []
    for step in range(STEPS):
        x = make_batch((BATCH, N_FEATURES), sparsity, importance, g, device)
        x_hat = model(x)
        loss = loss_fn(x_hat, x, importance)
        opt.zero_grad(); loss.backward(); opt.step()
        losses.append(float(loss))

    l0 = float(np.mean(losses[:20]))
    l_inf = float(np.mean(losses[-200:]))
    total_drop = max(l0 - l_inf, 1e-9)

    # (2) training dynamics: speed to 95% of total reduction
    target = l0 - 0.95 * total_drop
    t95 = next((i for i, v in enumerate(losses) if v <= target), STEPS)
    # abruptness: largest fractional drop over a 100-step window, relative to total drop
    arr = np.asarray(losses)
    w = 100
    windowed = arr[:-w] - arr[w:]
    abruptness = float(windowed.max() / total_drop) if len(windowed) else 0.0
    alpha = power_law_exponent(losses, l_inf)

    # (1) superposition
    interference, fpd, represented = superposition_metrics(model.W)

    # (3) adversarial vulnerability: one-step L2 FGM on a fresh held-out batch
    gv = torch.Generator().manual_seed(9000 + seed)
    xv = make_batch((1024, N_FEATURES), sparsity, importance, gv, device).requires_grad_(True)
    base = loss_fn(model(xv), xv, importance)
    (grad,) = torch.autograd.grad(base, xv)
    gnorm = grad.reshape(grad.shape[0], -1).norm(dim=1, keepdim=True).clamp_min(1e-12)
    delta = EPS_ADV * grad / gnorm
    with torch.no_grad():
        xadv = (xv + delta).clamp(0, 1)
        adv = loss_fn(model(xadv), xv.detach(), importance)   # error vs the TRUE features
    vuln = float((adv - base.detach()) / base.detach().clamp_min(1e-9))
    sensitivity = float(grad.reshape(grad.shape[0], -1).norm(dim=1).mean())

    return dict(sparsity=sparsity, seed=seed, l0=l0, l_inf=l_inf,
                interference=interference, fpd=fpd, represented=represented,
                t95=int(t95), abruptness=abruptness, power_law_alpha=alpha,
                vulnerability=vuln, sensitivity=sensitivity,
                loss_curve=[float(v) for v in arr[::50]])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sparsities = [0.0, 0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.99]
    seeds = [0, 1, 2, 3, 4]
    runs = []
    t0 = time.time()
    meta = dict(n_features=N_FEATURES, m_hidden=M_HIDDEN, importance_decay=IMPORTANCE_DECAY,
                steps=STEPS, batch=BATCH, lr=LR, eps_adv=EPS_ADV, repr_thresh=REPR_THRESH,
                sparsities=sparsities, seeds=seeds)
    total = len(sparsities) * len(seeds)
    for S in sparsities:
        for sd in seeds:
            r = train_once(S, sd)
            runs.append(r)
            print(f"[{len(runs)}/{total}] S={S:<5} seed={sd}  interf={r['interference']:.3f} "
                  f"fpd={r['fpd']:.2f} t95={r['t95']:<5} abrupt={r['abruptness']:.3f} "
                  f"vuln={r['vulnerability']:.3f} sens={r['sensitivity']:.3f} "
                  f"alpha={r['power_law_alpha']}", flush=True)
            # incremental write: nothing is lost if interrupted
            meta["seconds"] = round(time.time() - t0, 1)
            meta["completed"] = len(runs)
            (OUT / "SWEEP.json").write_text(json.dumps(dict(meta=meta, runs=runs), indent=1))
    print(f"\nwrote {OUT / 'SWEEP.json'}  ({meta['seconds']}s, {len(runs)} runs)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
