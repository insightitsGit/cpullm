"""Combined-method pilot (stage G) — SAM x width factorial.

Grounded stage-C relation (frontier_sharpness-aware_minimization_pilot2): the corpus
asserts, unconditionally, that Sharpness-Aware Minimization (SAM) *increases*
generalization (2010.01412, 2110.08529, 2410.14802). The LLM reasoning panel sharpened
the hidden moderator into a falsifiable, simulable prediction:

    H1: SAM's test-accuracy gain over a matched base optimizer is NOT width-invariant --
        there is a non-zero optimizer x width interaction.
    H0 (null): SAM gain is flat across width.

This mirrors our validated grokking/Muon result (an optimizer's effect is conditional on
a second factor) and is the named optimizer x architecture pilot in
experiments/COMBINED-DISCOVERY-METHOD.md.

Design (cheap, deterministic, CPU-only):
  - Task: MNIST, SMALL training subset (real generalization gap, where a flat-minima
    method can actually help). Fixed test set.
  - Model: MLP 784 -> H -> 10. Widths H in WIDTHS.
  - Optimizers: base = SGD+momentum; sam = SAM(rho) wrapping the SAME SGD+momentum.
  - PAIRED: identical init and identical minibatch order per (width, seed) across the two
    optimizers, so gain(H,seed) = acc_sam - acc_base is a clean paired contrast.
  - Fixed budget (same steps/lr/batch for both); the only difference is the SAM ascent step.
  - Metric per run: final + best test accuracy, final train accuracy.

Writes SAM_WIDTH.json incrementally (survives a container recycle).
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "sam_width"
OUT.mkdir(parents=True, exist_ok=True)
CACHE = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")
torch.set_num_threads(4)

# small train -> real generalization gap; large held-out test for low-variance acc
N_TRAIN, N_TEST = 2000, 8000
STEPS, BATCH, LR, MOM = 3000, 128, 0.05, 0.9
RHO = 0.05                      # SAM neighbourhood radius (Foret et al. default)
WIDTHS = [16, 32, 64, 128, 256, 512]
SEEDS = [0, 1, 2, 3, 4]


def load_mnist():
    xp, yp = CACHE / "mnist_X.npy", CACHE / "mnist_y.npy"
    X, y = np.load(xp), np.load(yp)
    return (X / 255.0).astype("float32"), y.astype("int64")


class MLP(torch.nn.Module):
    def __init__(self, H, seed):
        super().__init__()
        g = torch.Generator().manual_seed(1000 + seed)
        self.l1 = torch.nn.Linear(784, H)
        self.l2 = torch.nn.Linear(H, 10)
        with torch.no_grad():
            for lin in (self.l1, self.l2):
                torch.nn.init.kaiming_uniform_(lin.weight, a=5 ** 0.5, generator=g)
                fan_in = lin.weight.size(1)
                bound = 1.0 / (fan_in ** 0.5)
                lin.bias.uniform_(-bound, bound, generator=g)

    def forward(self, x):
        return self.l2(torch.relu(self.l1(x)))


def grad_norm(params):
    return torch.norm(torch.stack([p.grad.norm() for p in params if p.grad is not None]))


def run(Xtr, ytr, Xte, yte, H, seed, use_sam):
    torch.manual_seed(1000 + seed)
    model = MLP(H, seed)
    params = list(model.parameters())
    opt = torch.optim.SGD(params, lr=LR, momentum=MOM)
    lossf = torch.nn.CrossEntropyLoss()
    # identical minibatch stream per (seed) regardless of optimizer
    rng = np.random.default_rng(7000 + seed)
    n = Xtr.shape[0]

    def test_acc(X, y):
        model.eval()
        with torch.no_grad():
            pred = model(X).argmax(1)
            return (pred == y).float().mean().item()

    best_te = 0.0
    for step in range(STEPS):
        idx = rng.integers(0, n, size=BATCH)
        xb = Xtr[idx]; yb = ytr[idx]
        model.train()
        if use_sam:
            # 1) grad at w
            opt.zero_grad()
            lossf(model(xb), yb).backward()
            gnorm = grad_norm(params) + 1e-12
            eps = [RHO * p.grad / gnorm for p in params]
            with torch.no_grad():
                for p, e in zip(params, eps):
                    p.add_(e)
            # 2) grad at w+eps, restore, step with base opt
            opt.zero_grad()
            lossf(model(xb), yb).backward()
            with torch.no_grad():
                for p, e in zip(params, eps):
                    p.sub_(e)
            opt.step()
        else:
            opt.zero_grad()
            lossf(model(xb), yb).backward()
            opt.step()
        if (step + 1) % 200 == 0 or step == STEPS - 1:
            te = test_acc(Xte, yte)
            best_te = max(best_te, te)
    tr = test_acc(Xtr, ytr)
    te = test_acc(Xte, yte)
    best_te = max(best_te, te)
    return dict(train_acc=tr, test_acc=te, best_test_acc=best_te)


def main():
    t0 = time.time()
    Xall, yall = load_mnist()
    # fixed split (seed-independent) so every run sees the same train/test examples
    r = np.random.default_rng(12345)
    perm = r.permutation(Xall.shape[0])
    tr_idx = perm[:N_TRAIN]; te_idx = perm[N_TRAIN:N_TRAIN + N_TEST]
    Xtr = torch.from_numpy(Xall[tr_idx]); ytr = torch.from_numpy(yall[tr_idx])
    Xte = torch.from_numpy(Xall[te_idx]); yte = torch.from_numpy(yall[te_idx])
    print(f"data: train={N_TRAIN} test={N_TEST}", flush=True)

    meta = dict(task="mnist-small", n_train=N_TRAIN, n_test=N_TEST, steps=STEPS,
                batch=BATCH, lr=LR, momentum=MOM, rho=RHO, widths=WIDTHS, seeds=SEEDS,
                paired=True, prediction="SAM gain over base is not width-invariant")
    results = []
    outp = OUT / "SAM_WIDTH.json"
    total = len(WIDTHS) * len(SEEDS)
    done = 0
    for H in WIDTHS:
        for seed in SEEDS:
            rb = run(Xtr, ytr, Xte, yte, H, seed, use_sam=False)
            rs = run(Xtr, ytr, Xte, yte, H, seed, use_sam=True)
            gain = rs["test_acc"] - rb["test_acc"]
            row = dict(width=H, seed=seed,
                       base_test=rb["test_acc"], sam_test=rs["test_acc"],
                       base_train=rb["train_acc"], sam_train=rs["train_acc"],
                       base_best=rb["best_test_acc"], sam_best=rs["best_test_acc"],
                       gain=gain)
            results.append(row)
            done += 1
            json.dump(dict(meta=meta, results=results), open(outp, "w"), indent=1)
            print(f"[{done}/{total}] H={H:4d} seed={seed} "
                  f"base={rb['test_acc']:.4f} sam={rs['test_acc']:.4f} "
                  f"gain={gain:+.4f} ({time.time()-t0:.0f}s)", flush=True)
    print(f"DONE {total} runs in {time.time()-t0:.0f}s -> {outp}", flush=True)


if __name__ == "__main__":
    main()
