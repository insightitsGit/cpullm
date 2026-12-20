"""Real-network check of the superposition double-edge on MNIST.

Toy-model finding: more superposition -> faster/more-universal training AND higher
adversarial vulnerability. On real data we test the transferable, safety-relevant leg:
does the DEGREE of superposition predict adversarial vulnerability for a real classifier
on real data under a real gradient attack -- and what does it trade off against?

Knob = hidden WIDTH H (the canonical way to induce superposition: a narrow layer is under
capacity pressure and must pack many features into few neurons; a wide layer can stay
closer to monosemantic). Fixed task (standard MNIST, no input masking), fixed training
budget. Per run (width x seed):
  - superposition  = normalized off-diagonal interference of the first-layer Gram W1 W1^T,
    and representation participation-ratio fraction PR/H (lower = more packing);
  - training speed = steps to 95% of final train accuracy;
  - adversarial vulnerability = clean_test_acc - FGSM_adv_test_acc (eps=0.1);
  - clean_test_acc = reported, so we can ask whether superposition predicts vulnerability
    beyond what accuracy/capacity explains.

CPU only. MNIST via sklearn fetch_openml (cached to scratch npy).
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
CACHE = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")
torch.set_num_threads(4)

N_TRAIN, N_TEST = 12000, 4000
STEPS, BATCH, LR = 4000, 256, 1e-3
EPS_ADV = 0.06
EPS_LIST = [0.03, 0.06, 0.1]
WIDTHS = [8, 12, 16, 24, 32, 48, 64, 128, 256]
SEEDS = [0, 1, 2]


def load_mnist():
    xp, yp = CACHE / "mnist_X.npy", CACHE / "mnist_y.npy"
    if xp.exists() and yp.exists():
        X, y = np.load(xp), np.load(yp)
    else:
        from sklearn.datasets import fetch_openml
        X, y = fetch_openml("mnist_784", version=1, return_X_y=True, as_frame=False, parser="liac-arff")
        X, y = X.astype("float32"), y.astype("int64")
        np.save(xp, X); np.save(yp, y)
    return (X / 255.0).astype("float32"), y.astype("int64")


class MLP(torch.nn.Module):
    def __init__(self, H, seed):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.l1 = torch.nn.Linear(784, H)
        self.l2 = torch.nn.Linear(H, 10)
        for p in self.parameters():
            if p.dim() == 2:
                torch.nn.init.kaiming_uniform_(p, a=5 ** 0.5, generator=g)
        self.pre = None

    def forward(self, x):
        h = torch.relu(self.l1(x)); self.pre = h
        return self.l2(h)


def superposition_interference(W):
    Wc = W.detach()
    norms2 = (Wc ** 2).sum(1)
    G = Wc @ Wc.T
    off = G - torch.diag(torch.diag(G))
    return float((off ** 2).sum() / (norms2 ** 2).sum().clamp_min(1e-9))


def participation_ratio(acts):
    c = torch.cov(acts.T.detach())
    ev = torch.linalg.eigvalsh(c).clamp_min(0)
    return float((ev.sum() ** 2) / (ev ** 2).sum().clamp_min(1e-12))


def run(H, seed, Xtr, ytr, Xte, yte):
    g = torch.Generator().manual_seed(seed)
    model = MLP(H, seed)
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    n = Xtr.shape[0]
    accs = []
    for step in range(STEPS):
        idx = torch.randint(0, n, (BATCH,), generator=g)
        xb, yb = Xtr[idx], ytr[idx]
        logits = model(xb)
        loss = torch.nn.functional.cross_entropy(logits, yb)
        opt.zero_grad(); loss.backward(); opt.step()
        accs.append(float((logits.argmax(1) == yb).float().mean()))

    arr = np.convolve(accs, np.ones(50) / 50, "valid")
    final = float(np.mean(arr[-50:]))
    t95 = int(next((i for i, v in enumerate(arr) if v >= 0.95 * final), len(arr)))

    xte = Xte.clone().requires_grad_(True)
    logits = model(xte)
    clean = float((logits.argmax(1) == yte).float().mean())
    loss = torch.nn.functional.cross_entropy(logits, yte)
    (grad,) = torch.autograd.grad(loss, xte)
    adv_acc, vuln = {}, {}
    for eps in EPS_LIST:
        xadv = (xte + eps * grad.sign()).clamp(0, 1).detach()
        with torch.no_grad():
            a = float((model(xadv).argmax(1) == yte).float().mean())
        adv_acc[str(eps)] = a
        vuln[str(eps)] = clean - a
    with torch.no_grad():
        model(Xte); pr = participation_ratio(model.pre)

    interf = superposition_interference(model.l1.weight)
    return dict(H=H, seed=seed, interference=interf, part_ratio=pr, pr_frac=pr / H,
                t95=t95, final_train_acc=final, clean_test_acc=clean,
                adv_acc=adv_acc, vulnerability=vuln[str(EPS_ADV)], vuln_by_eps=vuln)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    X, y = load_mnist()
    rng = np.random.default_rng(0)
    perm = rng.permutation(len(X))
    tr, te = perm[:N_TRAIN], perm[N_TRAIN:N_TRAIN + N_TEST]
    Xtr, ytr = torch.tensor(X[tr]), torch.tensor(y[tr])
    Xte, yte = torch.tensor(X[te]), torch.tensor(y[te])

    runs, t0 = [], time.time()
    for H in WIDTHS:
        for sd in SEEDS:
            r = run(H, sd, Xtr, ytr, Xte, yte)
            runs.append(r)
            print(f"H={H:<4} seed={sd} interf={r['interference']:.3f} PR/H={r['pr_frac']:.2f} "
                  f"t95={r['t95']:<4} clean={r['clean_test_acc']:.3f} "
                  f"vuln@.06={r['vulnerability']:.3f} vuln@.03={r['vuln_by_eps']['0.03']:.3f}", flush=True)
            meta = dict(widths=WIDTHS, seeds=SEEDS, n_train=N_TRAIN, n_test=N_TEST,
                        steps=STEPS, batch=BATCH, lr=LR, eps_adv=EPS_ADV,
                        seconds=round(time.time() - t0, 1), completed=len(runs))
            (OUT / "MNIST.json").write_text(json.dumps(dict(meta=meta, runs=runs), indent=1))
    print(f"\nwrote {OUT / 'MNIST.json'} ({meta['seconds']}s)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
