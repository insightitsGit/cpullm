"""Single grokking run for the 2x2 factorial test of the engine-surfaced hypothesis:

  "Misalignment of low-loss regions (train-data fraction) and the Muon optimizer may
   jointly drive grokking, and their effects may compound."  [UNVERIFIED_HYPOTHESIS]

Task: modular addition  c = (a + b) mod p  (the canonical grokking benchmark).
Model: embed(a), embed(b) -> concat -> 1 hidden-layer MLP -> logits over p classes.
Factors:
  --opt {adamw,muon}            Factor A (optimizer)
  --frac <float>                Factor B (train-data fraction; low = misaligned)
Matched across arms: weight decay, width, init, steps, batch=full. LR may be set per arm.
Outputs a per-run JSON with the full train/val accuracy trajectory, the grok step
(first step val_acc >= 0.9), the memorise step (train_acc >= 0.99), the grokking gap,
and a misalignment proxy (val loss at the train optimum region).

CPU-only friendly. No external data, no network. Deterministic per seed.
"""
from __future__ import annotations
import argparse, json, math, time
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F


# ----- Muon optimizer (minimal, faithful to Keller Jordan's reference) -----
def zeropower_via_newtonschulz5(G, steps=5, eps=1e-7):
    assert G.ndim == 2
    a, b, c = 3.4445, -4.7750, 2.0315
    X = G.float()
    X = X / (X.norm() + eps)
    transposed = G.size(0) > G.size(1)
    if transposed:
        X = X.T
    for _ in range(steps):
        A = X @ X.T
        B = b * A + c * (A @ A)
        X = a * X + B @ X
    if transposed:
        X = X.T
    return X


class Muon(torch.optim.Optimizer):
    """Muon for 2D weight matrices (orthogonalised momentum). 1D/embedding params
    should be given to AdamW instead. Decoupled weight decay."""
    def __init__(self, params, lr=0.02, momentum=0.95, weight_decay=0.0, ns_steps=5):
        super().__init__(params, dict(lr=lr, momentum=momentum, weight_decay=weight_decay, ns_steps=ns_steps))

    @torch.no_grad()
    def step(self):
        for group in self.param_groups:
            lr, mom, wd, ns = group["lr"], group["momentum"], group["weight_decay"], group["ns_steps"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                g = p.grad
                st = self.state[p]
                if "buf" not in st:
                    st["buf"] = torch.zeros_like(g)
                buf = st["buf"]
                buf.mul_(mom).add_(g)
                upd = zeropower_via_newtonschulz5(buf, steps=ns)
                scale = max(1.0, p.size(0) / p.size(1)) ** 0.5
                if wd:
                    p.mul_(1 - lr * wd)
                p.add_(upd, alpha=-lr * scale)


class MLP(nn.Module):
    def __init__(self, p, d=128, h=256):
        super().__init__()
        self.emb = nn.Embedding(p, d)
        self.fc1 = nn.Linear(2 * d, h, bias=False)
        self.fc2 = nn.Linear(h, p, bias=False)

    def forward(self, ab):
        e = self.emb(ab)                       # (N,2,d)
        x = e.reshape(e.size(0), -1)           # (N,2d)
        return self.fc2(F.relu(self.fc1(x)))


def make_data(p, frac, seed):
    a = torch.arange(p).repeat_interleave(p)
    b = torch.arange(p).repeat(p)
    ab = torch.stack([a, b], 1)
    c = (a + b) % p
    g = torch.Generator().manual_seed(seed)
    perm = torch.randperm(p * p, generator=g)
    ntr = int(frac * p * p)
    tr, te = perm[:ntr], perm[ntr:]
    return ab[tr], c[tr], ab[te], c[te]


def acc(model, ab, y):
    with torch.no_grad():
        return (model(ab).argmax(1) == y).float().mean().item()


def run(opt_name, frac, seed, p=71, d=128, h=256, wd=2.0, steps=12000, lr=None, log_every=50):
    torch.manual_seed(seed)
    xtr, ytr, xte, yte = make_data(p, frac, seed)
    model = MLP(p, d, h)

    if opt_name == "adamw":
        lr = lr or 1e-3
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd, betas=(0.9, 0.98))
        muon = None
    else:  # muon on 2D hidden weights, AdamW on embeddings+readout (matched wd)
        lr = lr or 2e-2
        muon_p = [model.fc1.weight, model.fc2.weight]
        adam_p = [model.emb.weight]
        muon = Muon(muon_p, lr=lr, momentum=0.95, weight_decay=wd)
        opt = torch.optim.AdamW(adam_p, lr=1e-3, weight_decay=wd, betas=(0.9, 0.98))

    traj, grok_step, mem_step = [], None, None
    t0 = time.time()
    for s in range(steps + 1):
        model.train()
        opt.zero_grad()
        if muon:
            muon.zero_grad()
        loss = F.cross_entropy(model(xtr), ytr)
        loss.backward()
        opt.step()
        if muon:
            muon.step()
        if s % log_every == 0:
            tra, tea = acc(model, xtr, ytr), acc(model, xte, yte)
            trl = loss.item()
            with torch.no_grad():
                tel = F.cross_entropy(model(xte), yte).item()
            traj.append(dict(step=s, train_acc=tra, test_acc=tea, train_loss=trl, test_loss=tel))
            if mem_step is None and tra >= 0.99:
                mem_step = s
            if grok_step is None and tea >= 0.90:
                grok_step = s
            if grok_step is not None and s >= grok_step + 500:
                break  # grokked; stop early to save CPU
    return dict(
        opt=opt_name, frac=frac, seed=seed, p=p, d=d, h=h, wd=wd, lr=lr, steps_run=s,
        grok_step=grok_step, mem_step=mem_step,
        grok_gap=(None if (grok_step is None or mem_step is None) else grok_step - mem_step),
        final_test_acc=traj[-1]["test_acc"], final_train_acc=traj[-1]["train_acc"],
        wall_s=round(time.time() - t0, 1), trajectory=traj,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--opt", choices=["adamw", "muon"], required=True)
    ap.add_argument("--frac", type=float, required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--p", type=int, default=71)
    ap.add_argument("--wd", type=float, default=2.0)
    ap.add_argument("--steps", type=int, default=12000)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--out", type=str, default=None)
    a = ap.parse_args()
    r = run(a.opt, a.frac, a.seed, p=a.p, wd=a.wd, steps=a.steps, lr=a.lr)
    print(json.dumps({k: v for k, v in r.items() if k != "trajectory"}, indent=1))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(r))
        print("wrote", a.out)
