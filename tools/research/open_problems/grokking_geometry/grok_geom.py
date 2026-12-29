"""A1 -> T0 attempt: grokking on a 1-layer TRANSFORMER with a DIRECT geometric
misalignment measure (gradient alignment between train and val loss), replacing the
train-fraction proxy of the T3 version.

Task: modular addition c=(a+b) mod p, tokens [a, b, =] -> predict c at last position.
Optimizers: adamw | muon (Muon on 2D weights, AdamW on embeddings/readout; matched wd).
Split structures (manipulate misalignment at FIXED data fraction):
  random   - uniform random holdout
  block_a  - hold out a contiguous block of `a` values
  block_sum- hold out a contiguous band of (a+b) mod p
Direct misalignment: M = 1 - mean cos(grad_train, grad_val) over the memorization window
  (steps with train_acc>=0.9 and test_acc<0.9). Also min-cos and basin offset at the end.

CPU-only, deterministic per seed. No network, no external data.
"""
from __future__ import annotations
import argparse, json, math, time
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F


# ---- Muon (faithful minimal, from the T3 harness) ----
def zeropower_via_newtonschulz5(G, steps=5, eps=1e-7):
    assert G.ndim == 2
    a, b, c = 3.4445, -4.7750, 2.0315
    X = G.float(); X = X / (X.norm() + eps)
    transposed = G.size(0) > G.size(1)
    if transposed: X = X.T
    for _ in range(steps):
        A = X @ X.T; B = b * A + c * (A @ A); X = a * X + B @ X
    if transposed: X = X.T
    return X


class Muon(torch.optim.Optimizer):
    def __init__(self, params, lr=0.02, momentum=0.95, weight_decay=0.0, ns_steps=5):
        super().__init__(params, dict(lr=lr, momentum=momentum, weight_decay=weight_decay, ns_steps=ns_steps))
    @torch.no_grad()
    def step(self):
        for group in self.param_groups:
            lr, mom, wd, ns = group["lr"], group["momentum"], group["weight_decay"], group["ns_steps"]
            for p in group["params"]:
                if p.grad is None: continue
                g = p.grad; st = self.state[p]
                if "buf" not in st: st["buf"] = torch.zeros_like(g)
                buf = st["buf"]; buf.mul_(mom).add_(g)
                upd = zeropower_via_newtonschulz5(buf, steps=ns)
                scale = max(1.0, p.size(0) / p.size(1)) ** 0.5
                if wd: p.mul_(1 - lr * wd)
                p.add_(upd, alpha=-lr * scale)


# ---- 1-layer transformer (standard grokking architecture) ----
class OneLayerTransformer(nn.Module):
    def __init__(self, p, d=128, heads=4, dmlp=512):
        super().__init__()
        self.p = p
        self.tok = nn.Embedding(p + 1, d)          # p symbols + '=' token (id=p)
        self.pos = nn.Embedding(3, d)
        self.attn = nn.MultiheadAttention(d, heads, batch_first=True, bias=False)
        self.mlp1 = nn.Linear(d, dmlp, bias=False)
        self.mlp2 = nn.Linear(dmlp, d, bias=False)
        self.unemb = nn.Linear(d, p, bias=False)

    def forward(self, ab):
        n = ab.size(0)
        eq = torch.full((n, 1), self.p, dtype=torch.long)
        toks = torch.cat([ab, eq], dim=1)           # (n,3): a,b,=
        x = self.tok(toks) + self.pos(torch.arange(3))
        a, _ = self.attn(x, x, x, need_weights=False)
        x = x + a
        x = x + self.mlp2(F.relu(self.mlp1(x)))
        return self.unemb(x[:, -1, :])              # logits at '=' position

    def matrix_params(self):
        return [self.mlp1.weight, self.mlp2.weight,
                self.attn.in_proj_weight, self.attn.out_proj.weight]
    def other_params(self):
        mats = set(id(p) for p in self.matrix_params())
        return [p for p in self.parameters() if id(p) not in mats]


def make_data(p, frac, seed, split="random"):
    a = torch.arange(p).repeat_interleave(p)
    b = torch.arange(p).repeat(p)
    ab = torch.stack([a, b], 1); c = (a + b) % p
    g = torch.Generator().manual_seed(seed)
    N = p * p; ntr = int(frac * N)
    if split == "random":
        perm = torch.randperm(N, generator=g); tr, te = perm[:ntr], perm[ntr:]
    elif split == "block_a":
        # hold out a contiguous block of `a` values as test (size tuned to ~ 1-frac)
        n_hold = max(1, round((1 - frac) * p)); start = int(torch.randint(0, p, (1,), generator=g))
        hold = torch.tensor([(start + i) % p for i in range(n_hold)])
        te_mask = torch.isin(a, hold); tr = (~te_mask).nonzero(as_tuple=True)[0]; te = te_mask.nonzero(as_tuple=True)[0]
    elif split == "block_sum":
        s = (a + b) % p; n_hold = max(1, round((1 - frac) * p))
        start = int(torch.randint(0, p, (1,), generator=g))
        hold = torch.tensor([(start + i) % p for i in range(n_hold)])
        te_mask = torch.isin(s, hold); tr = (~te_mask).nonzero(as_tuple=True)[0]; te = te_mask.nonzero(as_tuple=True)[0]
    else:
        raise ValueError(split)
    return ab[tr], c[tr], ab[te], c[te]


def acc(model, ab, y):
    with torch.no_grad():
        return (model(ab).argmax(1) == y).float().mean().item()


def grad_vec(model, xb, yb, idx=None):
    """flat gradient of CE loss wrt matrix params (the Muon-optimized geometry).
    idx: optional fixed subsample indices to keep the measure cheap."""
    if idx is not None:
        xb, yb = xb[idx], yb[idx]
    model.zero_grad(set_to_none=True)
    loss = F.cross_entropy(model(xb), yb)
    g = torch.autograd.grad(loss, model.matrix_params(), retain_graph=False, create_graph=False)
    return torch.cat([t.reshape(-1) for t in g]), loss.item()


def run(opt_name, split, frac, seed, p=59, d=128, wd=1.0, steps=20000, lr=None, log_every=50, progress=None):
    torch.manual_seed(seed)
    xtr, ytr, xte, yte = make_data(p, frac, seed, split)
    if len(ytr) == 0 or len(yte) == 0:
        return dict(opt=opt_name, split=split, frac=frac, seed=seed, error="empty split")
    model = OneLayerTransformer(p, d)

    if opt_name == "adamw":
        lr = lr or 1e-3
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd, betas=(0.9, 0.98)); muon = None
    else:
        lr = lr or 2e-2
        muon = Muon(model.matrix_params(), lr=lr, momentum=0.95, weight_decay=wd)
        opt = torch.optim.AdamW(model.other_params(), lr=1e-3, weight_decay=wd, betas=(0.9, 0.98))

    # fixed subsamples for the (cheap) direct misalignment measure
    gsub = torch.Generator().manual_seed(seed + 777); nsub = min(512, len(ytr), len(yte))
    itr = torch.randperm(len(ytr), generator=gsub)[:nsub]
    ite = torch.randperm(len(yte), generator=gsub)[:nsub]
    cos_every = 200  # measure misalignment at most this often

    traj, grok_step, mem_step = [], None, None
    cos_window = []   # cos(grad_train, grad_val) during memorization window
    t0 = time.time(); prog = Path(progress) if progress else None
    for s in range(steps + 1):
        model.train(); opt.zero_grad()
        if muon: muon.zero_grad()
        loss = F.cross_entropy(model(xtr), ytr); loss.backward()
        opt.step()
        if muon: muon.step()
        if s % log_every == 0:
            tra, tea = acc(model, xtr, ytr), acc(model, xte, yte)
            with torch.no_grad():
                tel = F.cross_entropy(model(xte), yte).item()
            traj.append(dict(step=s, train_acc=tra, test_acc=tea, train_loss=loss.item(), test_loss=tel))
            if mem_step is None and tra >= 0.99: mem_step = s
            if grok_step is None and tea >= 0.90: grok_step = s
            # DIRECT misalignment: grad cosine during memorization (memorized, not grokked), cheap subsample
            if tra >= 0.90 and tea < 0.90 and s % cos_every == 0:
                gt, _ = grad_vec(model, xtr, ytr, itr); gv, _ = grad_vec(model, xte, yte, ite)
                cos_window.append(F.cosine_similarity(gt, gv, dim=0).item())
            if prog and s % 500 == 0:
                prog.write_text(f"{opt_name} {split} seed{seed} step{s} tr{tra:.2f} te{tea:.2f} "
                                f"grok{grok_step} mem{mem_step} {round(time.time()-t0)}s\n")
            if grok_step is not None and s >= grok_step + 300: break
    M_mean = (1 - sum(cos_window) / len(cos_window)) if cos_window else None  # higher = more misaligned
    M_min_cos = min(cos_window) if cos_window else None
    return dict(
        opt=opt_name, split=split, frac=frac, seed=seed, p=p, d=d, wd=wd, lr=lr, steps_run=s,
        grok_step=grok_step, mem_step=mem_step,
        grok_gap=(None if (grok_step is None or mem_step is None) else grok_step - mem_step),
        misalign_M=M_mean, min_cos=M_min_cos, n_cos=len(cos_window),
        final_test_acc=traj[-1]["test_acc"], final_train_acc=traj[-1]["train_acc"],
        n_train=int(len(ytr)), n_test=int(len(yte)),
        wall_s=round(time.time() - t0, 1), trajectory=traj,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--opt", choices=["adamw", "muon"], required=True)
    ap.add_argument("--split", choices=["random", "block_a", "block_sum"], default="random")
    ap.add_argument("--frac", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--p", type=int, default=59)
    ap.add_argument("--wd", type=float, default=1.0)
    ap.add_argument("--steps", type=int, default=20000)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--out", type=str, default=None)
    ap.add_argument("--progress", type=str, default=None)
    a = ap.parse_args()
    r = run(a.opt, a.split, a.frac, a.seed, p=a.p, wd=a.wd, steps=a.steps, lr=a.lr, progress=a.progress)
    print(json.dumps({k: v for k, v in r.items() if k != "trajectory"}, indent=1))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(r)); print("wrote", a.out)
