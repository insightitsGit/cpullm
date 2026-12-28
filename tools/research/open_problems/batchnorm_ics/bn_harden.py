#!/usr/bin/env python3
"""Discovery #11 HARDENING: stress-test "ICS is a bystander; gradient conditioning carries BN's benefit".

H1 architecture robustness: across depths/widths/activations, is BN still faster + higher max-LR while ICS
   stays ~equal to plain (bystander)?
H2 falsifiable alternative conditioner: if CONDITIONING (not BN's batch-statistics ICS-removal) is the lever,
   then a DIFFERENT normalizer that also conditions gradients -- LayerNorm -- should also train fast at high LR.
H3 decoy (ill-conditioning without ICS): worsen gradient conditioning via a bad init gain while leaving ICS
   roughly unchanged; if conditioning is causal, speed and max-LR should fall as the gain detunes.
"""
import os, json
from pathlib import Path
import numpy as np
import torch, torch.nn as nn

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/batchnorm_ics"
CACHE = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")
N_TRAIN, N_PROBE, BATCH = 8000, 512, 128

X = np.load(CACHE / "mnist_X.npy").astype("float32") / 255.0
y = np.load(CACHE / "mnist_y.npy").astype("int64")
r = np.random.default_rng(0).permutation(len(X)); X, y = X[r], y[r]
Xtr = torch.tensor(X[:N_TRAIN]); Ytr = torch.tensor(y[:N_TRAIN])
Xpb = torch.tensor(X[N_TRAIN:N_TRAIN + N_PROBE]); Ypb = torch.tensor(y[N_TRAIN:N_TRAIN + N_PROBE])


class Net(nn.Module):
    def __init__(self, depth, width, norm, act, seed, gain=1.0):
        super().__init__(); torch.manual_seed(seed)
        self.depth, self.width, self.norm, self.act = depth, width, norm, act
        dims = [784] + [width] * depth + [10]
        self.lins = nn.ModuleList([nn.Linear(dims[i], dims[i + 1]) for i in range(len(dims) - 1)])
        if gain != 1.0:                       # H3 decoy: detune init scale -> ill-conditioned gradients
            with torch.no_grad():
                for lin in self.lins:
                    lin.weight.mul_(gain)
        if norm == "batch":
            self.norms = nn.ModuleList([nn.BatchNorm1d(width) for _ in range(depth)])
        elif norm == "layer":
            self.norms = nn.ModuleList([nn.LayerNorm(width) for _ in range(depth)])
        else:
            self.norms = nn.ModuleList([nn.Identity() for _ in range(depth)])

    def forward(self, x):
        h = x; a = torch.relu if self.act == "relu" else torch.tanh
        for i, lin in enumerate(self.lins[:-1]):
            h = a(self.norms[i](lin(h)))
        return self.lins[-1](h)


def speed_of(net, lr=0.1, steps=1200, thresh=0.3, seed=0):
    opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
    gen = torch.Generator().manual_seed(100 + seed); net.train(); hit = steps
    for step in range(steps):
        bi = torch.randint(0, N_TRAIN, (BATCH,), generator=gen)
        opt.zero_grad(); loss = nn.functional.cross_entropy(net(Xtr[bi]), Ytr[bi])
        if not torch.isfinite(loss): return steps
        loss.backward(); opt.step()
        if step % 10 == 0:
            with torch.no_grad():
                net.eval(); tl = nn.functional.cross_entropy(net(Xpb), Ypb).item(); net.train()
            if tl < thresh: return step
    return hit


def max_stable_lr(make_net, seed):
    best = 0.0
    for lr in [0.03, 0.1, 0.3, 1.0, 3.0]:
        net = make_net(); opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
        gen = torch.Generator().manual_seed(7 + seed); ok = True; net.train()
        for _ in range(200):
            bi = torch.randint(0, N_TRAIN, (BATCH,), generator=gen)
            opt.zero_grad(); loss = nn.functional.cross_entropy(net(Xtr[bi]), Ytr[bi])
            if not torch.isfinite(loss): ok = False; break
            loss.backward(); opt.step()
        with torch.no_grad():
            net.eval(); fl = nn.functional.cross_entropy(net(Xpb), Ypb).item()
        if ok and np.isfinite(fl) and fl < 1.5: best = lr
    return best


def ics_proxy(net, seed=0):
    """Santurkar gradient-shift: middle-layer grad change after an upstream-only step. Train a little first."""
    opt = torch.optim.SGD(net.parameters(), lr=0.05, momentum=0.9)
    gen = torch.Generator().manual_seed(300 + seed); net.train()
    for _ in range(120):
        bi = torch.randint(0, N_TRAIN, (BATCH,), generator=gen)
        opt.zero_grad(); loss = nn.functional.cross_entropy(net(Xtr[bi]), Ytr[bi])
        if not torch.isfinite(loss): return float("nan")
        loss.backward(); opt.step()
    net.eval()
    mid = net.depth // 2

    def mid_grad():
        net.zero_grad(); l = nn.functional.cross_entropy(net(Xpb), Ypb)
        return torch.autograd.grad(l, net.lins[mid].weight)[0].detach().clone()
    g0 = mid_grad()
    up = [net.lins[li].weight for li in range(mid)]
    saved = [p.detach().clone() for p in up]
    net.zero_grad(); lp = nn.functional.cross_entropy(net(Xpb), Ypb)
    gup = torch.autograd.grad(lp, up)
    with torch.no_grad():
        for p, g in zip(up, gup): p.add_(-0.2 * g)
    g1 = mid_grad()
    with torch.no_grad():
        for p, s in zip(up, saved): p.copy_(s)
    return float((g0 - g1).norm())


def main():
    out = {}

    # ---- H1: architecture robustness (plain vs BN) ----
    configs = [(5, 64, "relu"), (9, 64, "relu"), (7, 128, "relu"), (7, 64, "tanh")]
    h1 = []
    for depth, width, act in configs:
        for norm in ["none", "batch"]:
            sp, ic, ml = [], [], []
            for s in [0, 1]:
                mk = lambda: Net(depth, width, norm, act, s)
                sp.append(speed_of(mk(), seed=s)); ic.append(ics_proxy(mk(), seed=s)); ml.append(max_stable_lr(mk, s))
            h1.append(dict(config=f"d{depth}w{width}-{act}", norm=norm,
                           speed=float(np.mean(sp)), ICS=float(np.nanmean(ic)), max_lr=float(np.mean(ml))))
            print(f"H1 {h1[-1]['config']:12s} {norm:5s}: speed={h1[-1]['speed']:6.0f} "
                  f"ICS={h1[-1]['ICS']:.3f} maxLR={h1[-1]['max_lr']:.2f}")
    out["H1"] = h1

    # ---- H2: alternative conditioner (LayerNorm) ----
    h2 = []
    for norm in ["none", "batch", "layer"]:
        sp, ic, ml = [], [], []
        for s in [0, 1]:
            mk = lambda: Net(7, 64, norm, "relu", s)
            sp.append(speed_of(mk(), seed=s)); ic.append(ics_proxy(mk(), seed=s)); ml.append(max_stable_lr(mk, s))
        h2.append(dict(norm=norm, speed=float(np.mean(sp)), ICS=float(np.nanmean(ic)), max_lr=float(np.mean(ml))))
        print(f"H2 {norm:6s}: speed={h2[-1]['speed']:6.0f} ICS={h2[-1]['ICS']:.3f} maxLR={h2[-1]['max_lr']:.2f}")
    out["H2"] = h2

    # ---- H3: decoy -- detune init gain (ill-condition) on a plain net; ICS ~ flat, speed should fall ----
    h3 = []
    for gain in [0.5, 1.0, 2.0, 4.0, 8.0]:
        sp, ic, ml = [], [], []
        for s in [0, 1]:
            mk = lambda: Net(7, 64, "none", "relu", s, gain=gain)
            sp.append(speed_of(mk(), seed=s)); ic.append(ics_proxy(mk(), seed=s)); ml.append(max_stable_lr(mk, s))
        h3.append(dict(gain=gain, speed=float(np.mean(sp)), ICS=float(np.nanmean(ic)), max_lr=float(np.mean(ml))))
        print(f"H3 gain={gain:<4}: speed={h3[-1]['speed']:6.0f} ICS={h3[-1]['ICS']:.3f} maxLR={h3[-1]['max_lr']:.2f}")
    out["H3"] = h3

    # summary stats
    bn_faster = all(next(h["speed"] for h in h1 if h["config"] == c and h["norm"] == "batch")
                    < next(h["speed"] for h in h1 if h["config"] == c and h["norm"] == "none")
                    for c in {h["config"] for h in h1})
    out["summary"] = dict(
        H1_bn_faster_all_configs=bool(bn_faster),
        H2_layernorm_like_bn=bool(h2[2]["speed"] < 0.5 * h2[0]["speed"] and h2[2]["max_lr"] >= h2[1]["max_lr"] * 0.5),
        H3_corr_speed_maxlr=float(np.corrcoef([h["speed"] for h in h3], [h["max_lr"] for h in h3])[0, 1]),
        H3_ics_range=float(max(h["ICS"] for h in h3) - min(h["ICS"] for h in h3)))
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "HARDEN.json"), "w"), indent=2, default=float)
    print("\nsummary:", json.dumps(out["summary"], indent=2))
    print("wrote", os.path.join(OUT, "HARDEN.json"))


if __name__ == "__main__":
    main()
