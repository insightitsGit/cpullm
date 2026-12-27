#!/usr/bin/env python3
"""
Discovery #10 - Do flat minima cause generalization?

Reconciliation: the sharpness->generalization link is carried by a GAUGE coordinate
(the ReLU rescaling imbalance). Raw sharpness predicts the generalization gap only on
the BALANCED submanifold that optimizers occupy; Dinh's rescaling attack injects
imbalance (moves off-manifold) and destroys the link, while a scale-invariant (ASAM)
sharpness quotients out the gauge and stays predictive.

Model: homogeneous 2-layer ReLU net  f(x) = B @ relu(A @ x)   (no bias; positive homogeneity).
Rescaling symmetry (per hidden unit j):  A[j,:] -> a*A[j,:],  B[:,j] -> B[:,j]/a   (function unchanged).
Conserved-under-gradient-flow imbalance:  I_j = ||A[j,:]||^2 - ||B[:,j]||^2   (Du et al. 2018).

Outputs FLAT.json (consumed by flat_plot.py).
CPU-only, numpy. ~1 min.
"""
import json, os, numpy as np

OUT = "/home/user/cpullm/output/open_problems/flat_minima_generalization"
RNG = np.random.default_rng(20261227)

D, H_TEACHER = 8, 4
SIG_RAW   = 0.03      # absolute perturbation scale (raw sharpness)
SIG_ADAPT = 0.08      # relative perturbation scale (adaptive/ASAM sharpness)
M_PERT    = 128       # perturbation draws for finite-difference sharpness


# ---------------- model ----------------
def relu(z): return np.maximum(z, 0.0)

def forward(A, B, X):              # X: (n,D) -> (n,O)
    return relu(X @ A.T) @ B.T

def mse(A, B, X, Y):
    r = forward(A, B, X) - Y
    return 0.5 * np.mean(np.sum(r * r, axis=1))

def grads(A, B, X, Y):
    n = X.shape[0]
    Z = X @ A.T                    # (n,H)
    Hd = relu(Z)                   # (n,H)
    P = Hd @ B.T                   # (n,O)
    R = (P - Y) / n                # (n,O)
    gB = R.T @ Hd                  # (O,H)
    dHd = R @ B                    # (n,H)
    dZ = dHd * (Z > 0)             # (n,H)
    gA = dZ.T @ X                  # (H,D)
    return gA, gB


def train(seed, n_train, width, wd, noise, steps=1500, lr=0.08):
    rng = np.random.default_rng(seed)
    # fixed teacher (same across ensemble) for a comparable task
    tr = np.random.default_rng(777)
    At = tr.standard_normal((H_TEACHER, D)) / np.sqrt(D)
    Bt = tr.standard_normal((1, H_TEACHER))
    def teacher(X): return forward(At, Bt, X)

    Xtr = rng.standard_normal((n_train, D))
    Ytr = teacher(Xtr) + noise * rng.standard_normal((n_train, 1))
    Xte = rng.standard_normal((2000, D))
    Yte = teacher(Xte)                      # clean test target (generalization to truth)

    A = rng.standard_normal((width, D)) / np.sqrt(D)
    B = rng.standard_normal((1, width)) / np.sqrt(width)
    for _ in range(steps):
        gA, gB = grads(A, B, Xtr, Ytr)
        A -= lr * (gA + wd * A)
        B -= lr * (gB + wd * B)
    tr_loss = mse(A, B, Xtr, Ytr)
    te_loss = mse(A, B, Xte, Yte)
    # generalization error = test loss against the clean truth (lower = generalizes better)
    return dict(A=A, B=B, Xtr=Xtr, Ytr=Ytr, tr=tr_loss, te=te_loss, gap=te_loss)


# ---------------- diagnostics ----------------
def imbalance(A, B):
    I = np.sum(A * A, axis=1) - np.sum(B * B, axis=0)   # per unit
    return float(np.sqrt(np.mean(I * I)))               # RMS imbalance

def sharp_raw(A, B, X, Y, rng, sig=SIG_RAW, m=M_PERT):
    L0 = mse(A, B, X, Y); acc = 0.0
    for _ in range(m):
        dA = sig * rng.standard_normal(A.shape)
        dB = sig * rng.standard_normal(B.shape)
        acc += mse(A + dA, B + dB, X, Y) - L0
    return acc / m

def sharp_adapt(A, B, X, Y, rng, sig=SIG_ADAPT, m=M_PERT):  # noqa
    # ASAM-style: perturbation scaled by |param| -> invariant to per-coordinate rescaling
    L0 = mse(A, B, X, Y); acc = 0.0
    for _ in range(m):
        dA = sig * np.abs(A) * rng.standard_normal(A.shape)
        dB = sig * np.abs(B) * rng.standard_normal(B.shape)
        acc += mse(A + dA, B + dB, X, Y) - L0
    return acc / m

def rescale(A, B, alpha):            # per-unit gauge transform; function unchanged
    return A * alpha[:, None], B / alpha[None, :]

def balance(A, B):                   # move to the balanced representative of the gauge orbit
    na = np.linalg.norm(A, axis=1) + 1e-12
    nb = np.linalg.norm(B, axis=0) + 1e-12
    alpha = np.sqrt(nb / na)
    return rescale(A, B, alpha)


def corr(a, b):
    a = np.asarray(a); b = np.asarray(b)
    if np.std(a) < 1e-12 or np.std(b) < 1e-12: return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def main():
    # ---- ensemble of genuinely-trained models with a spread of real generalization gaps ----
    configs = []
    for seed in range(7):
        for n_train in (15, 25, 50, 120, 300):
            wd = RNG.choice([1e-4, 1e-3, 5e-3])
            noise = RNG.choice([0.1, 0.2, 0.35])
            configs.append((seed, int(n_train), 10, float(wd), float(noise)))

    models = [train(*c) for c in configs]
    gaps   = np.array([m["gap"] for m in models])

    rng = np.random.default_rng(1)
    S_raw0   = np.array([sharp_raw(m["A"], m["B"], m["Xtr"], m["Ytr"], rng) for m in models])
    S_adapt0 = np.array([sharp_adapt(m["A"], m["B"], m["Xtr"], m["Ytr"], rng) for m in models])
    imb0     = np.array([imbalance(m["A"], m["B"]) for m in models])

    # sanity: trained models sit near the balanced manifold (small imbalance)
    trained = dict(gap=gaps.tolist(), S_raw=S_raw0.tolist(), S_adapt=S_adapt0.tolist(),
                   imbalance=imb0.tolist(),
                   corr_raw=corr(S_raw0, gaps), corr_adapt=corr(S_adapt0, gaps))

    # ---- verify the rescaling is an exact function symmetry (Dinh attack is loss-preserving) ----
    m0 = models[0]
    alpha = np.exp(RNG.standard_normal(m0["A"].shape[0]))      # random per-unit gauge
    A1, B1 = rescale(m0["A"], m0["B"], alpha)
    f_before = forward(m0["A"], m0["B"], m0["Xtr"])
    f_after  = forward(A1, B1, m0["Xtr"])
    symmetry_max_abs_diff = float(np.max(np.abs(f_before - f_after)))

    # ---- Panel B: single moderate attack, raw vs adapt under identical function/gap ----
    rhoB = 1.0
    S_raw_att, S_adapt_att, imb_att = [], [], []
    ra = np.random.default_rng(2)
    for m in models:
        al = np.exp(rhoB * ra.standard_normal(m["A"].shape[0]))
        A1, B1 = rescale(m["A"], m["B"], al)
        S_raw_att.append(sharp_raw(A1, B1, m["Xtr"], m["Ytr"], ra))
        S_adapt_att.append(sharp_adapt(A1, B1, m["Xtr"], m["Ytr"], ra))
        imb_att.append(imbalance(A1, B1))
    attack = dict(rho=rhoB, gap=gaps.tolist(),
                  S_raw=S_raw_att, S_adapt=S_adapt_att, imbalance=imb_att,
                  corr_raw=corr(S_raw_att, gaps), corr_adapt=corr(S_adapt_att, gaps))

    # ---- Panel C: sweep attack strength; correlation vs injected imbalance ----
    # average the correlation over K independent attack realizations per rho (bands = +/-1 std)
    rhos = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0, 1.3]
    K = 25
    M_SWEEP = 64
    sweep = []
    for rho in rhos:
        rc = np.random.default_rng(100 + int(rho * 1000))
        cr, ca, ims = [], [], []
        for _ in range(K):
            sr, sa, im = [], [], []
            for m in models:
                al = np.exp(rho * rc.standard_normal(m["A"].shape[0]))
                A1, B1 = rescale(m["A"], m["B"], al)
                sr.append(sharp_raw(A1, B1, m["Xtr"], m["Ytr"], rc, m=M_SWEEP))
                sa.append(sharp_adapt(A1, B1, m["Xtr"], m["Ytr"], rc, m=M_SWEEP))
                im.append(imbalance(A1, B1))
            cr.append(corr(sr, gaps)); ca.append(corr(sa, gaps)); ims.append(np.mean(im))
        sweep.append(dict(rho=rho, mean_imbalance=float(np.mean(ims)),
                          corr_raw=float(np.mean(cr)), corr_raw_sd=float(np.std(cr)),
                          corr_adapt=float(np.mean(ca)), corr_adapt_sd=float(np.std(ca))))

    out = dict(
        meta=dict(D=D, H_teacher=H_TEACHER, width=10, n_models=len(models),
                  sig_raw=SIG_RAW, sig_adapt=SIG_ADAPT, m_pert=M_PERT,
                  symmetry_max_abs_fn_diff=symmetry_max_abs_diff),
        trained=trained, attack=attack, sweep=sweep)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "FLAT.json"), "w"), indent=2, default=float)

    print(f"n_models={len(models)}  gap range [{gaps.min():.3f}, {gaps.max():.3f}]")
    print(f"symmetry check: max |f_before-f_after| = {symmetry_max_abs_diff:.2e} (should be ~0)")
    print(f"trained mean imbalance = {np.mean(imb0):.3f}  (optimizers sit near balanced)")
    print(f"TRAINED : corr(raw,gap)={trained['corr_raw']:+.2f}   corr(adapt,gap)={trained['corr_adapt']:+.2f}")
    print(f"ATTACK  : corr(raw,gap)={attack['corr_raw']:+.2f}   corr(adapt,gap)={attack['corr_adapt']:+.2f}  (gap identical)")
    print("SWEEP rho -> (imbalance, corr_raw, corr_adapt):")
    for s in sweep:
        print(f"  rho={s['rho']:.2f}  imb={s['mean_imbalance']:6.2f}  raw={s['corr_raw']:+.2f}  adapt={s['corr_adapt']:+.2f}")
    print("wrote", os.path.join(OUT, "FLAT.json"))


if __name__ == "__main__":
    main()
