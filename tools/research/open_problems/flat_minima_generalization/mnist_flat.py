"""
Discovery #10 - REAL-NETWORK hardening on MNIST.

The toy result (synthetic linear teacher) says the sharpness->generalization link is
carried by a gauge coordinate (the ReLU rescaling imbalance). Here we test it on REAL
deep networks trained on REAL data, where we own the weights (gpt-style APIs can't be
used: the claim is about loss-landscape geometry, which needs white-box weights).

Net: homogeneous 2-layer ReLU MLP, NO bias:  logits = W2 @ relu(W1 x), 784->H->10.
The layer1<->layer2 rescaling W1->a*W1 (rows), W2->W2/a (cols) leaves the LOGITS exactly
unchanged, so it is an exact symmetry even with softmax cross-entropy.

Ensemble of genuinely-trained MNIST classifiers (varied n_train, label noise, weight
decay -> a spread of real generalization gaps). For each we measure raw sharpness,
adaptive (ASAM) sharpness, and imbalance; then apply the Dinh rescaling attack (logits
and generalization UNCHANGED) and recompute. CPU/torch, ~a few min.

Writes MNIST_FLAT.json.
"""
from __future__ import annotations
import json, os
from pathlib import Path
import numpy as np
import torch

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/flat_minima_generalization"
CACHE = Path("/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad")
DEV = "cpu"
H = 64
STEPS, BATCH, LR = 2500, 128, 5e-2
SIG_RAW, SIG_ADAPT, M_PERT = 0.02, 0.10, 48
SHARP_N = 2000          # train points used for sharpness eval
G = torch.Generator().manual_seed(20261227)


def load_mnist():
    X = np.load(CACHE / "mnist_X.npy"); y = np.load(CACHE / "mnist_y.npy")
    X = (X / 255.0).astype("float32")
    return X, y.astype("int64")

XALL, YALL = load_mnist()
# fixed test set
rng0 = np.random.default_rng(0)
perm = rng0.permutation(len(XALL))
TEST_IDX = perm[:4000]
POOL_IDX = perm[4000:]
Xte = torch.tensor(XALL[TEST_IDX], device=DEV); Yte = torch.tensor(YALL[TEST_IDX], device=DEV)


def init_net(seed):
    g = torch.Generator().manual_seed(seed)
    W1 = (torch.randn(H, 784, generator=g) / np.sqrt(784)).requires_grad_(True)
    W2 = (torch.randn(10, H, generator=g) / np.sqrt(H)).requires_grad_(True)
    return [W1, W2]

def logits(Ws, X):
    return torch.relu(X @ Ws[0].T) @ Ws[1].T

def celoss(Ws, X, Y):
    return torch.nn.functional.cross_entropy(logits(Ws, X), Y)

def accuracy(Ws, X, Y):
    with torch.no_grad():
        return (logits(Ws, X).argmax(1) == Y).float().mean().item()


N_TRAIN_FIX, NOISE_FIX, WD_FIX, EPOCHS = 4000, 0.10, 5e-4, 60

def train(seed, batch):
    # Keskar flatness knob: fix data, vary BATCH SIZE (large batch -> sharper -> worse gen).
    # Fixed epochs; LR linearly scaled with batch (standard recipe).
    g = np.random.default_rng(1000 + seed)
    idx = g.choice(POOL_IDX, size=N_TRAIN_FIX, replace=False)
    Xtr = torch.tensor(XALL[idx]); ytr = YALL[idx].copy()
    k = int(NOISE_FIX * N_TRAIN_FIX); flip = g.choice(N_TRAIN_FIX, size=k, replace=False)
    ytr[flip] = g.integers(0, 10, size=k)           # fixed modest label noise -> a real gap
    Ytr = torch.tensor(ytr)
    Ws = init_net(seed)
    lr = 5e-2 * batch / 128.0
    opt = torch.optim.SGD(Ws, lr=lr, momentum=0.9, weight_decay=WD_FIX)
    nt = Xtr.shape[0]; steps = int(EPOCHS * nt / batch)
    for step in range(steps):
        bi = torch.randint(0, nt, (batch,), generator=G)
        opt.zero_grad(); celoss(Ws, Xtr[bi], Ytr[bi]).backward(); opt.step()
    with torch.no_grad():
        tr = celoss(Ws, Xtr, Ytr).item(); te = celoss(Ws, Xte, Yte).item()
    Wd = [w.detach().clone() for w in Ws]
    return dict(Ws=Wd, Xtr=Xtr.detach(), Ytr=Ytr.detach(), batch=batch,
                tr=tr, te=te, gap=te - tr,
                acc_tr=accuracy(Wd, Xtr, Ytr), acc_te=accuracy(Wd, Xte, Yte))


# ---------- gauge ops & sharpness (numpy-free, torch) ----------
def imbalance(Ws):
    inc = (Ws[0] ** 2).sum(1)        # ||row of W1||^2 per hidden unit
    out = (Ws[1] ** 2).sum(0)        # ||col of W2||^2 per hidden unit
    d = inc - out
    return float(torch.sqrt((d * d).mean()))

def rescale(Ws, alpha):              # per hidden unit; logits unchanged
    return [Ws[0] * alpha[:, None], Ws[1] / alpha[None, :]]

def balance(Ws):
    Ws = [w.clone() for w in Ws]
    for _ in range(3):
        inc = Ws[0].norm(dim=1) + 1e-12
        out = Ws[1].norm(dim=0) + 1e-12
        al = torch.sqrt(out / inc)
        Ws = [Ws[0] * al[:, None], Ws[1] / al[None, :]]
    return Ws

def sharp(Ws, X, Y, gen, kind="raw", m=M_PERT):
    with torch.no_grad():
        L0 = celoss(Ws, X, Y).item(); acc = 0.0
        gnorm = float(torch.sqrt(sum((w ** 2).sum() for w in Ws) / sum(w.numel() for w in Ws)))
        for _ in range(m):
            pert = []
            for w in Ws:
                e = torch.randn(w.shape, generator=gen)
                if kind == "raw":    pert.append(SIG_RAW * e)
                elif kind == "adapt":pert.append(SIG_ADAPT * w.abs() * e)
                elif kind == "decoy":pert.append(SIG_ADAPT * gnorm * e)
            acc += celoss([w + p for w, p in zip(Ws, pert)], X, Y).item() - L0
    return acc / m

def corr(a, b):
    a = np.asarray(a); b = np.asarray(b)
    if np.std(a) < 1e-12 or np.std(b) < 1e-12: return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def main():
    configs = []
    for seed in range(3):
        for batch in (16, 32, 64, 128, 256, 512, 1024, 2048):
            configs.append((seed, batch))
    print(f"training {len(configs)} real MNIST nets (homogeneous, no bias; Keskar batch-size knob)...")
    models = []
    for i, c in enumerate(configs):
        m = train(*c); models.append(m)
        print(f"  [{i+1:2d}/{len(configs)}] seed={c[0]} batch={c[1]:5d}  "
              f"acc_tr={m['acc_tr']:.3f} acc_te={m['acc_te']:.3f} gap(CE)={m['gap']:+.3f} imb={imbalance(m['Ws']):.2f}")

    gaps = np.array([m["gap"] for m in models])
    gen = torch.Generator().manual_seed(0)
    # subsample a fixed set of train points per model for sharpness (speed + comparability)
    def sub(m):
        n = m["Xtr"].shape[0]; k = min(SHARP_N, n)
        ii = torch.randperm(n, generator=torch.Generator().manual_seed(5))[:k]
        return m["Xtr"][ii], m["Ytr"][ii]

    raw0, ad0, imb0 = [], [], []
    for m in models:
        Xs, Ys = sub(m)
        raw0.append(sharp(m["Ws"], Xs, Ys, gen, "raw"))
        ad0.append(sharp(m["Ws"], Xs, Ys, gen, "adapt"))
        imb0.append(imbalance(m["Ws"]))
    trained = dict(gap=gaps.tolist(), S_raw=raw0, S_adapt=ad0, imbalance=imb0,
                   acc_te=[m["acc_te"] for m in models],
                   corr_raw=corr(raw0, gaps), corr_adapt=corr(ad0, gaps),
                   mean_imbalance=float(np.mean(imb0)))
    print(f"\nTRAINED : mean imbalance={np.mean(imb0):.2f}  corr(raw,gap)={trained['corr_raw']:+.2f}  corr(adapt,gap)={trained['corr_adapt']:+.2f}")

    # ---- measure-level invariance: per-model sharpness before vs after one attack ----
    raw_after, ad_after = [], []
    gc0 = torch.Generator().manual_seed(999)
    for m in models:
        al = torch.exp(1.0 * torch.randn(H, generator=gc0))
        Wa = rescale(m["Ws"], al); Xs, Ys = sub(m)
        raw_after.append(sharp(Wa, Xs, Ys, gen, "raw"))
        ad_after.append(sharp(Wa, Xs, Ys, gen, "adapt"))
    def medrel(before, after):
        b = np.array(before); a = np.array(after)
        return float(np.median(np.abs(a - b) / (np.abs(b) + 1e-9)))
    invariance = dict(raw_before=raw0, raw_after=raw_after, adapt_before=ad0, adapt_after=ad_after,
                      raw_med_relchange=medrel(raw0, raw_after), adapt_med_relchange=medrel(ad0, ad_after))
    print(f"INVAR   : median |dS|/S under attack  raw={invariance['raw_med_relchange']:.2f}  adapt={invariance['adapt_med_relchange']:.2f}")

    # ---- Dinh attack: logits & generalization identical; raw vs adaptive ----
    K = 12
    cr, ca, imb_att = [], [], []
    logit_drift = 0.0
    for k in range(K):
        gc = torch.Generator().manual_seed(300 + k)
        sr, sa = [], []
        for m in models:
            al = torch.exp(1.0 * torch.randn(H, generator=gc))
            Wa = rescale(m["Ws"], al)
            Xs, Ys = sub(m)
            if k == 0:
                with torch.no_grad():
                    logit_drift = max(logit_drift, float((logits(Wa, Xs) - logits(m["Ws"], Xs)).abs().max()))
                imb_att.append(imbalance(Wa))
            sr.append(sharp(Wa, Xs, Ys, gc, "raw"))
            sa.append(sharp(Wa, Xs, Ys, gc, "adapt"))
        cr.append(corr(sr, gaps)); ca.append(corr(sa, gaps))
    attack = dict(corr_raw=float(np.mean(cr)), corr_raw_sd=float(np.std(cr)),
                  corr_adapt=float(np.mean(ca)), corr_adapt_sd=float(np.std(ca)),
                  mean_imbalance=float(np.mean(imb_att)), logit_max_abs_drift=logit_drift)
    print(f"symmetry check: max |logits_before-after| under attack = {logit_drift:.2e} (should be ~0)")
    print(f"ATTACK  : corr(raw,gap)={attack['corr_raw']:+.2f}+-{attack['corr_raw_sd']:.2f}  "
          f"corr(adapt,gap)={attack['corr_adapt']:+.2f}+-{attack['corr_adapt_sd']:.2f}  (gap identical)")

    # ---- H2 bound: raw-vs-balanced discrepancy tracks imbalance ----
    pts_imb, pts_delta = [], []
    for m in models:
        Xs, Ys = sub(m)
        Sbal = sharp(balance(m["Ws"]), Xs, Ys, gen, "raw")
        for rho in (0.0, 0.3, 0.6, 1.0):
            gc = torch.Generator().manual_seed(42)
            al = torch.exp(rho * torch.randn(H, generator=gc))
            Wa = rescale(m["Ws"], al)
            Sraw = sharp(Wa, Xs, Ys, gen, "raw")
            pts_imb.append(imbalance(Wa)); pts_delta.append(abs(Sraw - Sbal) / (abs(Sbal) + 1e-9))
    li = np.log10(np.array(pts_imb) + 1e-6); ld = np.log10(np.array(pts_delta) + 1e-9)
    msk = np.isfinite(li) & np.isfinite(ld)
    slope = float(np.polyfit(li[msk], ld[msk], 1)[0]); r2 = corr(li[msk], ld[msk]) ** 2
    bound = dict(imbalance=pts_imb, rel_discrepancy=pts_delta, loglog_slope=slope, loglog_r2=r2)
    print(f"H2 bound: log-log slope={slope:+.2f}  R^2={r2:.2f}")

    out = dict(meta=dict(H=H, epochs=EPOCHS, n_models=len(models), sig_raw=SIG_RAW, sig_adapt=SIG_ADAPT,
                         m_pert=M_PERT, symmetry_logit_drift=attack["logit_max_abs_drift"]),
               trained=trained, invariance=invariance, attack=attack, bound=bound)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "MNIST_FLAT.json"), "w"), indent=2, default=float)
    print("wrote", os.path.join(OUT, "MNIST_FLAT.json"))


if __name__ == "__main__":
    main()
