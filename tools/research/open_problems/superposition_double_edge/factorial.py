"""Sparsity x width factorial in the Elhage toy model (reviewer item P2.3).

Thesis to test: input-sparsity-induced superposition and capacity(width)-induced
superposition are DIFFERENT mechanisms with OPPOSITE efficiency signatures.
- Toy result: raising input sparsity S raises superposition AND speeds training.
- MNIST result: narrowing width (capacity pressure) raises superposition but SLOWS training.

Crossing the two knobs in one model settles whether that is a real distinction: if so,
at fixed width, more S -> faster; at fixed S, narrower width -> slower, even though BOTH
raise the superposition metric.

n=40 features fixed. width m in {5,10,20,40}; sparsity S in {0.0,0.5,0.9,0.99}; 3 seeds.
Per cell: superposition (interference), training speed (t95), power-law alpha, vulnerability.
CPU only.
"""
from __future__ import annotations
import json, math, time
from pathlib import Path
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
torch.set_num_threads(4)

N = 40
DECAY = 0.9
STEPS, BATCH, LR, EPS = 6000, 1024, 1e-3, 0.1
WIDTHS = [5, 10, 20, 40]
SPARS = [0.0, 0.5, 0.9, 0.99]
SEEDS = [0, 1, 2]


class Toy(torch.nn.Module):
    def __init__(self, m, seed):
        super().__init__()
        gg = torch.Generator().manual_seed(seed)
        self.W = torch.nn.Parameter(torch.empty(m, N).normal_(0, 1 / math.sqrt(N), generator=gg))
        self.b = torch.nn.Parameter(torch.zeros(N))

    def forward(self, x):
        return torch.relu((x @ self.W.T) @ self.W + self.b)


def interference(W):
    Wc = W.detach().T
    norms2 = (Wc ** 2).sum(1)
    G = Wc @ Wc.T
    off = G - torch.diag(torch.diag(G))
    return float((off ** 2).sum() / (norms2 ** 2).sum().clamp_min(1e-9))


def run(m, S, seed):
    g = torch.Generator().manual_seed(1000 + seed)
    imp = torch.tensor([DECAY ** i for i in range(N)])
    model = Toy(m, seed)
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    losses = []
    for _ in range(STEPS):
        pres = (torch.rand(BATCH, N, generator=g) > S).float()
        x = pres * torch.rand(BATCH, N, generator=g)
        xh = model(x)
        loss = (imp * (x - xh) ** 2).sum(1).mean()
        opt.zero_grad(); loss.backward(); opt.step()
        losses.append(float(loss))
    arr = np.asarray(losses)
    l0, linf = float(arr[:20].mean()), float(arr[-200:].mean())
    drop = max(l0 - linf, 1e-9)
    t95 = int(next((i for i, v in enumerate(arr) if v <= l0 - 0.95 * drop), STEPS))
    # power-law exponent
    t = np.arange(1, len(arr) + 1); y = arr - linf; msk = y > 1e-6
    alpha = float(-np.polyfit(np.log(t[msk]), np.log(y[msk]), 1)[0]) if msk.sum() > 20 else None
    # vulnerability (FGM L2)
    gv = torch.Generator().manual_seed(9000 + seed)
    pres = (torch.rand(1024, N, generator=gv) > S).float()
    xv = (pres * torch.rand(1024, N, generator=gv)).requires_grad_(True)
    base = (imp * (model(xv) - xv) ** 2).sum(1).mean()
    (grad,) = torch.autograd.grad(base, xv)
    delta = EPS * grad / grad.reshape(grad.shape[0], -1).norm(dim=1, keepdim=True).clamp_min(1e-12)
    with torch.no_grad():
        adv = (imp * (model((xv + delta).clamp(0, 1)) - xv.detach()) ** 2).sum(1).mean()
    vuln = float((adv - base.detach()) / base.detach().clamp_min(1e-9))
    return dict(m=m, S=S, seed=seed, interference=interference(model.W), t95=t95,
                alpha=alpha, vulnerability=vuln)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    runs, t0 = [], time.time()
    for m in WIDTHS:
        for S in SPARS:
            for sd in SEEDS:
                r = run(m, S, sd)
                runs.append(r)
                print(f"m={m:<3} S={S:<5} seed={sd} interf={r['interference']:.3f} "
                      f"t95={r['t95']:<5} alpha={r['alpha']:.2f} vuln={r['vulnerability']:.3f}", flush=True)
    (OUT / "FACTORIAL.json").write_text(json.dumps(
        dict(meta=dict(n=N, widths=WIDTHS, sparsities=SPARS, seeds=SEEDS, steps=STEPS,
                       seconds=round(time.time() - t0, 1)), runs=runs), indent=1))

    # cell means
    def mean(m, S, k):
        return float(np.mean([r[k] for r in runs if r["m"] == m and r["S"] == S]))
    print("\n== t95 (training speed, lower=faster) by width x sparsity ==")
    print("      " + "  ".join(f"S={S}" for S in SPARS))
    for m in WIDTHS:
        print(f"m={m:<3} " + "  ".join(f"{mean(m, S, 't95'):6.0f}" for S in SPARS))
    print("\n== interference (superposition) by width x sparsity ==")
    for m in WIDTHS:
        print(f"m={m:<3} " + "  ".join(f"{mean(m, S, 'interference'):6.2f}" for S in SPARS))
    print(f"\nwrote {OUT/'FACTORIAL.json'}")


if __name__ == "__main__":
    main()
