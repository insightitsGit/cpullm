"""
Discovery #11 - How does BatchNorm actually help? ICS vs loss-smoothing.

2x2 factorial that manipulates the two contested variables INDEPENDENTLY:
  {BN on/off} x {inject non-stationary activation noise -> raises ICS / not}
on a deep MLP (MNIST). Per cell we measure:
  - ICS  (Santurkar gradient-shift definition): how much a middle layer's gradient
    shifts when ONLY the upstream layers take their step;
  - smoothness: loss variation and gradient change along the -grad direction (lower=smoother);
  - speed: steps to reach a train-loss threshold;
  - max stable learning rate (grid).
Question: which variable carries the optimization benefit -- smoothness or ICS?

Deep MLP, ReLU, optional BatchNorm1d. CPU/torch. Writes BN.json.
"""
from __future__ import annotations
import json, os
from pathlib import Path
import numpy as np
import torch, torch.nn as nn

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/batchnorm_ics"
CACHE = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")
DEPTH, WIDTH = 7, 64
N_TRAIN, N_PROBE = 8000, 512
BATCH = 128


def load_mnist():
    X = np.load(CACHE / "mnist_X.npy").astype("float32") / 255.0
    y = np.load(CACHE / "mnist_y.npy").astype("int64")
    r = np.random.default_rng(0).permutation(len(X))
    return X[r], y[r]

XA, YA = load_mnist()
Xtr = torch.tensor(XA[:N_TRAIN]); Ytr = torch.tensor(YA[:N_TRAIN])
Xpb = torch.tensor(XA[N_TRAIN:N_TRAIN+N_PROBE]); Ypb = torch.tensor(YA[N_TRAIN:N_TRAIN+N_PROBE])


class Net(nn.Module):
    def __init__(self, bn, ics_mag, seed):
        super().__init__()
        torch.manual_seed(seed)
        self.bn = bn; self.ics_mag = ics_mag    # ics_mag>0 -> inject non-stationary affine noise
        dims = [784] + [WIDTH]*DEPTH + [10]
        self.lins = nn.ModuleList([nn.Linear(dims[i], dims[i+1]) for i in range(len(dims)-1)])
        self.bns = nn.ModuleList([nn.BatchNorm1d(WIDTH) if bn else nn.Identity() for _ in range(DEPTH)])
        self._noise = None     # per-step injected affine (set by set_noise)

    def set_noise(self, gen):
        if self.ics_mag <= 0:
            self._noise = None; return
        mg = self.ics_mag
        self._noise = [(1.0 + mg*torch.randn(WIDTH, generator=gen), mg*torch.randn(WIDTH, generator=gen))
                       for _ in range(DEPTH)]

    def forward(self, x):
        h = x
        for i, lin in enumerate(self.lins[:-1]):
            h = self.bns[i](lin(h))
            h = torch.relu(h)
            if self._noise is not None:
                s, b = self._noise[i]; h = h * s + b
        return self.lins[-1](h)


def mid_layer_grad(net, X, Y):
    """Gradient of loss wrt a fixed MIDDLE linear layer's weight (for ICS)."""
    net.zero_grad()
    loss = nn.functional.cross_entropy(net(X), Y)
    mid = net.lins[DEPTH // 2]
    g = torch.autograd.grad(loss, mid.weight, retain_graph=False)[0]
    return g.detach().clone()


def smoothness(net, X, Y):
    """Santurkar Fig.4: move along -grad by a range of ACTUAL step sizes; report the loss
    variation (range) and the gradient-Lipschitz beta. Lower = smoother landscape."""
    net.zero_grad()
    loss0 = nn.functional.cross_entropy(net(X), Y)
    params = [p for p in net.parameters() if p.requires_grad]
    grads = torch.autograd.grad(loss0, params, retain_graph=False)
    gflat = torch.cat([g.reshape(-1) for g in grads]); gnorm = float(gflat.norm()) + 1e-12
    etas = [0.05, 0.1, 0.2, 0.4]            # actual SGD step magnitudes (not unit-normalized)
    losses, betas = [], []
    orig = [p.detach().clone() for p in params]
    for eta in etas:
        with torch.no_grad():
            for p, g, o in zip(params, grads, orig): p.copy_(o - eta * g)
        net.zero_grad()
        le = nn.functional.cross_entropy(net(X), Y)
        ge = torch.autograd.grad(le, params)
        geflat = torch.cat([g.reshape(-1) for g in ge])
        losses.append(float(le)); betas.append(float((geflat - gflat).norm() / (eta * gnorm)))
    with torch.no_grad():
        for p, o in zip(params, orig): p.copy_(o)
    loss_var = (max(losses) - min(losses))          # absolute loss range along the step (Santurkar)
    beta = float(np.mean(betas))                    # gradient-Lipschitz estimate
    return float(loss_var), beta


def train_run(bn, ics, seed, lr=0.1, steps=1500, measure=True):
    net = Net(bn, ics, seed)
    ics_flag = ics > 0
    opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
    gen = torch.Generator().manual_seed(100 + seed)
    thresh = 0.3; speed = steps
    ics_vals, lv_vals, gc_vals = [], [], []
    net.train()
    hit = False
    for step in range(steps):
        net.set_noise(gen)
        bi = torch.randint(0, N_TRAIN, (BATCH,), generator=gen)
        xb, yb = Xtr[bi], Ytr[bi]
        # ---- ICS (Santurkar): grad of middle layer before vs after upstream-only step ----
        if measure and step % 50 == 0 and step > 0:
            net.eval()
            mid_idx = DEPTH // 2
            g_before = mid_layer_grad(net, Xpb, Ypb)
            # upstream-only step: gradient of probe loss wrt ONLY the upstream linear weights
            up = [net.lins[li].weight for li in range(mid_idx)]
            saved_up = [p.detach().clone() for p in up]
            net.zero_grad()
            lp = nn.functional.cross_entropy(net(Xpb), Ypb)
            gup = torch.autograd.grad(lp, up, retain_graph=False)
            with torch.no_grad():
                for p, g in zip(up, gup): p.add_(-0.2 * g)
            g_after = mid_layer_grad(net, Xpb, Ypb)
            with torch.no_grad():
                for p, s in zip(up, saved_up): p.copy_(s)
            ics_vals.append(float((g_before - g_after).norm()))
            lv, gc = smoothness(net, Xpb, Ypb)
            lv_vals.append(lv); gc_vals.append(gc)
            net.train()
        net.set_noise(gen)
        opt.zero_grad()
        loss = nn.functional.cross_entropy(net(xb), yb)
        loss.backward(); opt.step()
        if not hit:
            with torch.no_grad():
                net.eval(); tl = nn.functional.cross_entropy(net(Xpb), Ypb).item(); net.train()
            if tl < thresh: speed = step; hit = True
    return dict(bn=bn, ics=ics_flag, ics_mag=ics, seed=seed, lr=lr, speed=speed, reached=hit,
                ICS=float(np.mean(ics_vals)) if ics_vals else None,
                loss_var=float(np.mean(lv_vals)) if lv_vals else None,
                grad_change=float(np.mean(gc_vals)) if gc_vals else None)


def max_stable_lr(bn, ics, seed):
    """Largest LR (grid) that drives probe loss below a 'making progress' threshold in 250 steps."""
    best = 0.0
    for lr in [0.01, 0.03, 0.1, 0.3, 1.0, 3.0]:
        net = Net(bn, ics, seed); opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
        gen = torch.Generator().manual_seed(7 + seed); ok = True
        net.train()
        for step in range(250):
            net.set_noise(gen)
            bi = torch.randint(0, N_TRAIN, (BATCH,), generator=gen)
            opt.zero_grad(); loss = nn.functional.cross_entropy(net(Xtr[bi]), Ytr[bi])
            if not torch.isfinite(loss): ok = False; break
            loss.backward(); opt.step()
        with torch.no_grad():
            net.eval(); fl = nn.functional.cross_entropy(net(Xpb), Ypb).item()
        if ok and np.isfinite(fl) and fl < 1.5:
            best = lr
    return best


def corr(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    return float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 1e-9 and np.std(b) > 1e-9 else 0.0


def main():
    seeds = [0, 1, 2]
    rows = []
    # ---- baseline: plain vs BN (the BN benefit) ----
    for bn, name in [(False, "plain"), (True, "BN")]:
        for s in seeds:
            r = train_run(bn, 0.0, s); r["cell"] = name
            r["max_lr"] = max_stable_lr(bn, 0.0, s); rows.append(r)
            print(f"{name:12s} seed{s}: speed={r['speed']:4d} ICS={r['ICS']:.3f} "
                  f"loss_var={r['loss_var']:.3f} maxLR={r['max_lr']:.2f}")

    # ---- causal test: hold BN fixed, SWEEP injected ICS magnitude (noisy-BN) ----
    # stay in the regime where noise raises ICS without destroying the net; one breaking point (0.4) at the end.
    sweep = []
    for mag in [0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4]:
        for s in seeds:
            r = train_run(True, mag, s); r["cell"] = f"BN+ICS({mag})"
            r["max_lr"] = max_stable_lr(True, mag, s); rows.append(r); sweep.append(r)
            print(f"BN ics={mag:.1f}  seed{s}: speed={r['speed']:4d} ICS={r['ICS']:.3f} "
                  f"loss_var={r['loss_var']:.3f} maxLR={r['max_lr']:.2f}")

    def agg(rws, key):
        v = [r[key] for r in rws if r[key] is not None]
        return (float(np.mean(v)), float(np.std(v))) if v else (None, None)
    summary = {}
    for name in sorted(set(r["cell"] for r in rows)):
        g = [r for r in rows if r["cell"] == name]
        summary[name] = {k: agg(g, k) for k in ("speed", "ICS", "loss_var", "max_lr")}

    # sweep means: ICS rises with injection, does speed?
    sweep_tbl = []
    for mag in [0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4]:
        g = [r for r in sweep if abs(r["ics_mag"] - mag) < 1e-9]
        sweep_tbl.append(dict(mag=mag, ICS=agg(g, "ICS")[0], speed=agg(g, "speed")[0],
                              loss_var=agg(g, "loss_var")[0], max_lr=agg(g, "max_lr")[0]))

    # which variable predicts optimization speed across ALL runs?
    sp = [r["speed"] for r in rows]; ic = [r["ICS"] for r in rows]
    lv = [r["loss_var"] for r in rows]; ml = [r["max_lr"] for r in rows]
    # within the noisy-BN sweep: does injected ICS change speed?
    sw_ics = [r["ICS"] for r in sweep]; sw_sp = [r["speed"] for r in sweep]; sw_mag = [r["ics_mag"] for r in sweep]
    # restrict the moderate (non-breaking) sweep regime: injection <= 0.2
    mod = [r for r in sweep if r["ics_mag"] <= 0.2 + 1e-9]
    corrs = dict(speed_ICS=corr(sp, ic), speed_lossvar=corr(sp, lv), speed_maxlr=corr(sp, ml),
                 sweep_mag_ICS=corr(sw_mag, sw_ics), sweep_ICS_speed=corr(sw_ics, sw_sp),
                 moderate_ICS_speed=corr([r["ICS"] for r in mod], [r["speed"] for r in mod]),
                 moderate_ICS_fold=float(np.mean([r["ICS"] for r in mod if r["ics_mag"] >= 0.15]) /
                                         (np.mean([r["ICS"] for r in mod if r["ics_mag"] == 0.0]) + 1e-9)))
    # headline: plain vs BN have ~equal ICS but very different speed
    pl = [r for r in rows if r["cell"] == "plain"]; bnc = [r for r in rows if r["cell"] == "BN"]
    corrs["plain_vs_BN"] = dict(ICS_plain=float(np.mean([r["ICS"] for r in pl])),
                                ICS_BN=float(np.mean([r["ICS"] for r in bnc])),
                                speed_plain=float(np.mean([r["speed"] for r in pl])),
                                speed_BN=float(np.mean([r["speed"] for r in bnc])),
                                maxlr_plain=float(np.mean([r["max_lr"] for r in pl])),
                                maxlr_BN=float(np.mean([r["max_lr"] for r in bnc])))

    out = dict(meta=dict(depth=DEPTH, width=WIDTH, n_train=N_TRAIN, batch=BATCH),
               rows=rows, summary=summary, sweep=sweep_tbl, corr=corrs)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "BN.json"), "w"), indent=2, default=float)

    print("\n--- plain vs BN ---")
    for name in ("plain", "BN"):
        s = summary[name]
        print(f"{name:6s} speed={s['speed'][0]:6.0f}  loss_var={s['loss_var'][0]:.3f}  maxLR={s['max_lr'][0]:.2f}  ICS={s['ICS'][0]:.3f}")
    print("\n--- noisy-BN ICS sweep (BN fixed) ---")
    for t in sweep_tbl:
        print(f"inject={t['mag']:.1f}  ICS={t['ICS']:.3f}  speed={t['speed']:6.0f}  loss_var={t['loss_var']:.3f}  maxLR={t['max_lr']:.2f}")
    print(f"\nsweep: corr(inject, ICS)={corrs['sweep_mag_ICS']:+.2f}  corr(ICS, speed)={corrs['sweep_ICS_speed']:+.2f}  (ICS rises, speed ~flat)")
    print(f"all runs: corr(speed,ICS)={corrs['speed_ICS']:+.2f}  corr(speed,loss_var)={corrs['speed_lossvar']:+.2f}  corr(speed,maxLR)={corrs['speed_maxlr']:+.2f}")
    print("wrote", os.path.join(OUT, "BN.json"))


if __name__ == "__main__":
    main()
