#!/usr/bin/env python3
"""Discovery #12 HARDENING: stress-test "the Adam-SGD gap is a tunable consequence of adaptivity, mediated by
the solution norm".

H1 real MNIST: does the test-error ~ solution-norm collapse hold on a real network (small-sample + label-noise
   regime that produces a genuine Adam-SGD gap)?
H2 falsifiable norm-matching: if the NORM is the mediator, explicitly controlling Adam's norm (an L2 penalty)
   should move its test error down ALONG the same collapse curve toward SGD -- closing the gap.
H3 mini-batch robustness: the main result was full-batch; does the adaptivity dial -> norm -> test collapse
   survive stochastic mini-batch gradients?
"""
import os, sys, json
from pathlib import Path
import numpy as np
import torch, torch.nn as nn

sys.path.insert(0, os.path.dirname(__file__))
from adam_sim import AdaptBlend, make_linear        # reuse the dial + linear problem


class MLP10(nn.Module):
    def __init__(self, d, h=256, seed=0):
        super().__init__(); torch.manual_seed(seed)
        self.net = nn.Sequential(nn.Linear(d, h), nn.ReLU(), nn.Linear(h, 10))
    def forward(self, x): return self.net(x)

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/adam_sgd_gap"
CACHE = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")


def corr(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    return float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 1e-9 and np.std(b) > 1e-9 else 0.0


# ----------------------------------------------------------------- H1 real MNIST
def h1_mnist():
    X = np.load(CACHE / "mnist_X.npy").astype("float32") / 255.0
    y = np.load(CACHE / "mnist_y.npy").astype("int64")
    r = np.random.default_rng(1).permutation(len(X)); X, y = X[r], y[r]
    ntr = 2000
    Xtr = X[:ntr].copy(); Ytr = y[:ntr].copy()
    # 15% label noise -> induces an overfitting regime where adaptivity hurts generalization
    g = np.random.default_rng(7); flip = g.random(ntr) < 0.15
    Ytr[flip] = g.integers(0, 10, flip.sum())
    Xte = X[ntr:ntr + 5000]; Yte = y[ntr:ntr + 5000]
    Xt = torch.tensor(Xtr); Yt = torch.tensor(Ytr); Xe = torch.tensor(Xte); Ye = torch.tensor(Yte)

    def run(a, seed):
        best = None
        for lr in [0.03, 0.01, 0.003, 0.001]:
            torch.manual_seed(seed); net = MLP10(784, h=256, seed=seed)
            opt = AdaptBlend(net.parameters(), lr=lr, a=a)
            gen = torch.Generator().manual_seed(seed)
            for _ in range(2500):
                bi = torch.randint(0, ntr, (128,), generator=gen)
                opt.zero_grad(); loss = nn.functional.cross_entropy(net(Xt[bi]), Yt[bi])
                if not torch.isfinite(loss): break
                loss.backward(); opt.step()
            with torch.no_grad():
                tr = (net(Xt).argmax(1) == Yt).float().mean().item()
                te = (net(Xe).argmax(1) == Ye).float().mean().item()
                wn = float(sum(p.pow(2).sum() for p in net.parameters()).sqrt())
            if best is None or tr > best[0]:
                best = (tr, te, wn)
        return best

    rows = []
    for a in [0.0, 0.25, 0.5, 0.75, 1.0]:
        for s in [0, 1]:
            tr, te, wn = run(a, s); rows.append(dict(a=a, seed=s, train_acc=tr, test_acc=te, wnorm=wn))
    curve = [(a, float(np.mean([r["test_acc"] for r in rows if r["a"] == a])),
              float(np.mean([r["wnorm"] for r in rows if r["a"] == a]))) for a in [0.0, 0.25, 0.5, 0.75, 1.0]]
    c = corr([r["wnorm"] for r in rows], [1 - r["test_acc"] for r in rows])
    return dict(rows=rows, curve=curve, corr_testerr_wnorm=c,
                sgd_acc=curve[0][1], adam_acc=curve[-1][1])


# ----------------------------------------------------------------- H2 norm-matching (falsifiable)
def h2_norm_matching():
    Xtr, ytr, Xte, yte, w_star = make_linear()
    Xt = torch.tensor(Xtr); yt = torch.tensor(ytr); Xe = torch.tensor(Xte); ye = torch.tensor(yte)

    def run(a, l2, seed, steps=6000):
        best = None
        for lr in [0.1, 0.03, 0.01, 0.003]:
            torch.manual_seed(seed); w = torch.zeros(Xt.shape[1], requires_grad=True)
            opt = AdaptBlend([w], lr=lr, a=a)
            for _ in range(steps):
                opt.zero_grad()
                loss = ((Xt @ w - yt) ** 2).mean() + l2 * (w ** 2).sum()
                loss.backward(); opt.step()
            with torch.no_grad():
                tr = ((Xt @ w - yt) ** 2).mean().item()
                te = ((Xe @ w - ye) ** 2).mean().item(); wn = w.norm().item()
            if best is None or tr < best[0]:
                best = (tr, te, wn)
        return best

    sgd = np.mean([run(0.0, 0.0, s)[1] for s in range(3)])           # SGD reference test MSE
    rows = []
    for l2 in [0.0, 0.003, 0.01, 0.03, 0.1, 0.3]:
        te = np.mean([run(1.0, l2, s)[1] for s in range(3)])          # full Adam + explicit L2
        wn = np.mean([run(1.0, l2, s)[2] for s in range(3)])
        rows.append(dict(l2=l2, test_mse=float(te), wnorm=float(wn)))
    best = min(rows, key=lambda r: r["test_mse"])
    return dict(sgd_test_mse=float(sgd), rows=rows, best=best,
                closes_gap=bool(best["test_mse"] < 0.5 * rows[0]["test_mse"]))


# ----------------------------------------------------------------- H3 mini-batch robustness
def h3_minibatch():
    Xtr, ytr, Xte, yte, w_star = make_linear(n=120)   # larger n so mini-batches make sense
    Xt = torch.tensor(Xtr); yt = torch.tensor(ytr); Xe = torch.tensor(Xte); ye = torch.tensor(yte)
    n = Xt.shape[0]

    def run(a, seed, bs=16, steps=8000):
        best = None
        for lr in [0.1, 0.03, 0.01, 0.003]:
            torch.manual_seed(seed); w = torch.zeros(Xt.shape[1], requires_grad=True)
            opt = AdaptBlend([w], lr=lr, a=a); gen = torch.Generator().manual_seed(seed)
            for _ in range(steps):
                bi = torch.randint(0, n, (bs,), generator=gen)
                opt.zero_grad(); loss = ((Xt[bi] @ w - yt[bi]) ** 2).mean()
                loss.backward(); opt.step()
            with torch.no_grad():
                tr = ((Xt @ w - yt) ** 2).mean().item()
                te = ((Xe @ w - ye) ** 2).mean().item(); wn = w.norm().item()
            if best is None or tr < best[0]:
                best = (tr, te, wn)
        return best

    rows = []
    for a in [0.0, 0.25, 0.5, 0.75, 1.0]:
        for s in range(3):
            tr, te, wn = run(a, s); rows.append(dict(a=a, seed=s, test_mse=te, wnorm=wn))
    curve = [(a, float(np.mean([r["test_mse"] for r in rows if r["a"] == a])),
              float(np.mean([r["wnorm"] for r in rows if r["a"] == a]))) for a in [0.0, 0.25, 0.5, 0.75, 1.0]]
    c = corr([r["wnorm"] for r in rows], [r["test_mse"] for r in rows])
    return dict(rows=rows, curve=curve, corr_testmse_wnorm=c,
                sgd=curve[0][1], adam=curve[-1][1])


def main():
    print("H1 real MNIST ..."); H1 = h1_mnist()
    print("H2 norm-matching ..."); H2 = h2_norm_matching()
    print("H3 mini-batch ..."); H3 = h3_minibatch()
    out = dict(H1=H1, H2=H2, H3=H3)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "ADAM_HARDEN.json"), "w"), indent=2, default=float)

    print("\n=== H1 real MNIST (small+label-noise) ===")
    for a, te, wn in H1["curve"]:
        print(f"  a={a:<4} test_acc={te:.3f}  ‖w‖={wn:.1f}")
    print(f"  gap SGD->Adam: {H1['sgd_acc']:.3f} -> {H1['adam_acc']:.3f}; corr(test_err,‖w‖)={H1['corr_testerr_wnorm']:+.2f}")
    print("\n=== H2 norm-matching (full Adam + explicit L2) ===")
    print(f"  SGD reference test_mse = {H2['sgd_test_mse']:.3f}")
    for r in H2["rows"]:
        print(f"  L2={r['l2']:<5} test_mse={r['test_mse']:.3f}  ‖w‖={r['wnorm']:.2f}")
    print(f"  best Adam+L2 test_mse={H2['best']['test_mse']:.3f} (closes gap: {H2['closes_gap']})")
    print("\n=== H3 mini-batch ===")
    for a, te, wn in H3["curve"]:
        print(f"  a={a:<4} test_mse={te:.3f}  ‖w‖={wn:.2f}")
    print(f"  corr(test_mse,‖w‖)={H3['corr_testmse_wnorm']:+.2f}")
    print("wrote", os.path.join(OUT, "ADAM_HARDEN.json"))


if __name__ == "__main__":
    main()
