#!/usr/bin/env python3
"""Discovery #12: the Adam-vs-SGD generalization gap as an implicit-regularization (solution-norm) effect.

Thesis: the gap is a property of the (optimizer x implicit regularization) pair, not the optimizer label.
The mediator is WHICH interpolator each optimizer selects, summarized by the solution norm. SGD's implicit
bias picks a small-norm interpolator (good); vanilla Adam picks a different, larger-norm one (worse);
decoupled weight decay (AdamW) is a direct knob on that norm and moves Adam back toward SGD.

Part 1: overparameterized linear regression with heterogeneous feature scales (d >> n, many interpolators).
Part 2: a small MLP on a synthetic task with nuisance features (confirms norm mediation beyond the linear case).
"""
import os, json
import numpy as np
import torch
import torch.nn as nn

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/adam_sgd_gap"
rng = np.random.default_rng(0)


class AdaptBlend(torch.optim.Optimizer):
    """Adam family with an adaptivity dial a in [0,1]:
       denom = (1-a)*1 + a*sqrt(vhat);  update = lr * mhat / (denom + eps).
       a=0 -> momentum SGD (no per-coordinate adaptivity);  a=1 -> Adam.
       Smoothly interpolates the SGD<->Adam implicit bias."""
    def __init__(self, params, lr=1e-2, a=1.0, b1=0.9, b2=0.999, eps=1e-8, weight_decay=0.0):
        super().__init__(params, dict(lr=lr, a=a, b1=b1, b2=b2, eps=eps, weight_decay=weight_decay))

    @torch.no_grad()
    def step(self):
        for grp in self.param_groups:
            lr, a, b1, b2, eps, wd = grp["lr"], grp["a"], grp["b1"], grp["b2"], grp["eps"], grp["weight_decay"]
            for p in grp["params"]:
                if p.grad is None:
                    continue
                g = p.grad
                st = self.state[p]
                if not st:
                    st["t"] = 0; st["m"] = torch.zeros_like(p); st["v"] = torch.zeros_like(p)
                st["t"] += 1; t = st["t"]
                m, v = st["m"], st["v"]
                m.mul_(b1).add_(g, alpha=1 - b1)
                v.mul_(b2).addcmul_(g, g, value=1 - b2)
                mhat = m / (1 - b1 ** t); vhat = v / (1 - b2 ** t)
                denom = (1 - a) + a * vhat.sqrt()
                if wd:
                    p.mul_(1 - lr * wd)                       # decoupled (AdamW-style) decay
                p.addcdiv_(mhat, denom + eps, value=-lr)


# ----------------------------------------------------------------------------- Part 1: linear regression
def make_linear(d=200, n=40, n_test=2000, k=6, seed=0):
    g = np.random.default_rng(seed)
    # heterogeneous feature scales: a few strong signal coords, many weak nuisance coords
    scales = np.ones(d)
    scales[k:] = 0.25            # nuisance coords are low-variance -> SGD(min-norm) ignores them,
    #                             Adam's per-coordinate normalization amplifies them -> overfits
    w_star = np.zeros(d); w_star[:k] = g.standard_normal(k) * 2.0
    def sample(m):
        X = g.standard_normal((m, d)) * scales
        y = X @ w_star + 0.1 * g.standard_normal(m)
        return X.astype(np.float32), y.astype(np.float32)
    Xtr, ytr = sample(n); Xte, yte = sample(n_test)
    return Xtr, ytr, Xte, yte, w_star


def _train_linear_once(Xt, yt, Xe, ye, a, lr, steps, wd, seed):
    torch.manual_seed(seed)
    w = torch.zeros(Xt.shape[1], requires_grad=True)
    opt = AdaptBlend([w], lr=lr, a=a, weight_decay=wd)
    for _ in range(steps):
        opt.zero_grad()
        (((Xt @ w - yt) ** 2).mean()).backward(); opt.step()
    with torch.no_grad():
        return (((Xt @ w - yt) ** 2).mean().item(), ((Xe @ w - ye) ** 2).mean().item(), w.norm().item())


def train_linear_a(Xtr, ytr, Xte, yte, a, steps=6000, wd=0.0, seed=0):
    """Train at adaptivity a; auto-pick lr (grid) so the model INTERPOLATES, then report that run.
    Comparing at interpolation isolates the implicit bias (which interpolator), not optimization speed."""
    Xt = torch.tensor(Xtr); yt = torch.tensor(ytr); Xe = torch.tensor(Xte); ye = torch.tensor(yte)
    best = None
    for lr in [0.3, 0.1, 0.03, 0.01, 0.003]:
        tr, te, wn = _train_linear_once(Xt, yt, Xe, ye, a, lr, steps, wd, seed)
        if np.isfinite(tr) and (best is None or tr < best[0]):
            best = (tr, te, wn, lr)
    tr, te, wn, lr = best
    return dict(a=a, wd=wd, lr=lr, train_mse=tr, test_mse=te, wnorm=wn)


def part1():
    Xtr, ytr, Xte, yte, w_star = make_linear()
    rows = []
    # adaptivity dial: a=0 (SGD) -> a=1 (Adam)
    for a in [0.0, 0.25, 0.5, 0.75, 1.0]:
        for s in range(3):
            rows.append({**train_linear_a(Xtr, ytr, Xte, yte, a, seed=s), "tag": f"a={a}"})
    # secondary knob: decoupled weight decay on full-Adam (AdamW); blunt but included honestly
    for wd in [0.0, 0.1, 0.3, 1.0, 3.0]:
        for s in range(3):
            rows.append({**train_linear_a(Xtr, ytr, Xte, yte, 1.0, wd=wd, seed=s), "tag": f"AdamW(wd={wd})"})
    return rows, float(np.linalg.norm(w_star))


# ----------------------------------------------------------------------------- Part 2: small MLP
def make_cls(d=120, n=120, n_test=3000, k=4, seed=1):
    g = np.random.default_rng(seed)
    w = np.zeros(d); w[:k] = g.standard_normal(k) * 1.5
    scales = np.ones(d); scales[k:] = 0.4
    def sample(m):
        X = g.standard_normal((m, d)) * scales
        logit = X @ w
        y = (logit + 0.3 * g.standard_normal(m) > 0).astype(np.int64)
        return X.astype(np.float32), y
    Xtr, ytr = sample(n); Xte, yte = sample(n_test)
    return Xtr, ytr, Xte, yte


class MLP(nn.Module):
    def __init__(self, d, h=256, seed=0):
        super().__init__(); torch.manual_seed(seed)
        self.net = nn.Sequential(nn.Linear(d, h), nn.ReLU(), nn.Linear(h, 2))
    def forward(self, x): return self.net(x)


def _train_mlp_once(Xt, yt, Xe, ye, d, a, lr, steps, seed):
    torch.manual_seed(seed)
    net = MLP(d, seed=seed)
    opt = AdaptBlend(net.parameters(), lr=lr, a=a)
    for _ in range(steps):
        opt.zero_grad()
        nn.functional.cross_entropy(net(Xt), yt).backward(); opt.step()
    with torch.no_grad():
        tr = (net(Xt).argmax(1) == yt).float().mean().item()
        te = (net(Xe).argmax(1) == ye).float().mean().item()
        wn = float(sum(p.pow(2).sum() for p in net.parameters()).sqrt())
    return tr, te, wn


def train_mlp_a(Xtr, ytr, Xte, yte, a, steps=2500, seed=0):
    """Adaptivity dial for the MLP; pick lr (grid) that best fits train (reach ~interpolation)."""
    Xt = torch.tensor(Xtr); yt = torch.tensor(ytr); Xe = torch.tensor(Xte); ye = torch.tensor(yte)
    best = None
    for lr in [0.03, 0.01, 0.003, 0.001]:
        tr, te, wn = _train_mlp_once(Xt, yt, Xe, ye, Xtr.shape[1], a, lr, steps, seed)
        if best is None or tr > best[0]:
            best = (tr, te, wn, lr)
    tr, te, wn, lr = best
    return dict(a=a, lr=lr, train_acc=tr, test_acc=te, wnorm=wn)


def part2():
    Xtr, ytr, Xte, yte = make_cls()
    rows = []
    for a in [0.0, 0.25, 0.5, 0.75, 1.0]:
        for s in range(3):
            rows.append({**train_mlp_a(Xtr, ytr, Xte, yte, a, seed=s), "tag": f"a={a}"})
    return rows


def mean_by(rows, tag, key):
    v = [r[key] for r in rows if r["tag"] == tag]
    return float(np.mean(v)) if v else None


def main():
    lin, wstar_norm = part1()
    mlp = part2()

    # --- Part 1 analysis ---
    a_tags = [f"a={a}" for a in [0.0, 0.25, 0.5, 0.75, 1.0]]
    a_curve = [(a, mean_by(lin, f"a={a}", "test_mse"), mean_by(lin, f"a={a}", "wnorm"),
                mean_by(lin, f"a={a}", "train_mse")) for a in [0.0, 0.25, 0.5, 0.75, 1.0]]
    sgd_te, adam_te = a_curve[0][1], a_curve[-1][1]
    sgd_wn, adam_wn = a_curve[0][2], a_curve[-1][2]
    wdv = [0.0, 0.1, 0.3, 1.0, 3.0]
    adamw_curve = [(wd, mean_by(lin, f"AdamW(wd={wd})", "test_mse"), mean_by(lin, f"AdamW(wd={wd})", "wnorm"))
                   for wd in wdv]
    best_adamw = min(adamw_curve, key=lambda x: x[1])
    # collapse across ALL linear runs: test error ~ solution norm, regardless of optimizer label
    wn = np.array([r["wnorm"] for r in lin]); te = np.array([r["test_mse"] for r in lin])
    corr_norm = float(np.corrcoef(wn, te)[0, 1])

    # --- Part 2 analysis ---
    a_curve2 = [(a, mean_by(mlp, f"a={a}", "test_acc"), mean_by(mlp, f"a={a}", "wnorm")) for a in [0.0, 0.25, 0.5, 0.75, 1.0]]
    sgd_acc, adam_acc = a_curve2[0][1], a_curve2[-1][1]
    wn2 = np.array([r["wnorm"] for r in mlp]); er2 = np.array([1 - r["test_acc"] for r in mlp])
    corr_norm2 = float(np.corrcoef(wn2, er2)[0, 1])

    out = dict(
        linear=dict(rows=lin, wstar_norm=wstar_norm, corr_testmse_wnorm=corr_norm,
                    a_curve=a_curve, adamw_curve=adamw_curve, best_adamw=best_adamw,
                    sgd=dict(test_mse=sgd_te, wnorm=sgd_wn), adam=dict(test_mse=adam_te, wnorm=adam_wn)),
        mlp=dict(rows=mlp, corr_testerr_wnorm=corr_norm2, a_curve=a_curve2,
                 sgd_acc=sgd_acc, adam_acc=adam_acc))
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "ADAM.json"), "w"), indent=2, default=float)

    print("=== Part 1: overparameterized linear regression (w* norm = %.2f) ===" % wstar_norm)
    print("adaptivity dial a (0=SGD .. 1=Adam):  a, test_mse, ‖w‖, train_mse")
    for a, t, w, tr in a_curve:
        print(f"   a={a:<4} test_mse={t:.3f}  ‖w‖={w:.2f}  (train={tr:.1e})")
    print(f"gap SGD->Adam: test_mse {sgd_te:.3f} -> {adam_te:.3f}  ({adam_te - sgd_te:+.3f})")
    print("decoupled weight decay on full Adam (blunt knob):  wd, test_mse, ‖w‖")
    for wd, t, w in adamw_curve:
        print(f"   wd={wd:<4} test_mse={t:.3f}  ‖w‖={w:.2f}")
    print(f"collapse: corr(test_mse, ‖w‖) across ALL linear runs = {corr_norm:+.2f}")
    print("\n=== Part 2: small MLP (test accuracy) ===")
    for a, acc, w in a_curve2:
        print(f"   a={a:<4} test_acc={acc:.3f}  ‖w‖={w:.2f}")
    print(f"gap SGD->Adam: test_acc {sgd_acc:.3f} -> {adam_acc:.3f}  ({sgd_acc - adam_acc:+.3f})")
    print(f"collapse: corr(test_err, ‖w‖) across ALL MLP runs = {corr_norm2:+.2f}")
    print("wrote", os.path.join(OUT, "ADAM.json"))


if __name__ == "__main__":
    main()
