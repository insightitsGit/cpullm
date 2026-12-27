#!/usr/bin/env python3
"""
Discovery #10 - HARDENING.

H1  Architecture robustness: the raw-collapse / adaptive-immune decoupling across
    widths and at depth 3 (more rescaling DOFs).
H2  The falsifiable bound: per-model discrepancy between raw sharpness and the
    balanced-representative sharpness is tightly predicted by imbalance.
H3  Invariance is what matters: a scale-invariant (ASAM) measure survives the Dinh
    attack; a plausible-but-wrong GLOBAL-norm normalization fails like raw.

Generic homogeneous ReLU MLP (no bias): f(x) = W_L relu(... relu(W_0 x)).
Writes HARDEN.json. CPU-only numpy, ~1-2 min.
"""
import json, os, numpy as np

OUT = "/home/user/cpullm/output/open_problems/flat_minima_generalization"
RNG = np.random.default_rng(20261227)
D, H_TEACHER = 8, 4
SIG_RAW, SIG_ADAPT, M = 0.03, 0.08, 96


# ---------------- generic homogeneous MLP ----------------
def relu(z): return np.maximum(z, 0.0)

def forward(Ws, X):
    a = X
    for l, W in enumerate(Ws):
        z = a @ W.T
        a = relu(z) if l < len(Ws) - 1 else z
    return a

def mse(Ws, X, Y):
    r = forward(Ws, X) - Y
    return 0.5 * np.mean(np.sum(r * r, axis=1))

def grads(Ws, X, Y):
    n = X.shape[0]; acts = [X]; zs = []
    a = X
    for l, W in enumerate(Ws):
        z = a @ W.T; zs.append(z)
        a = relu(z) if l < len(Ws) - 1 else z
        acts.append(a)
    g = [None] * len(Ws)
    delta = (acts[-1] - Y) / n                 # (n,out)
    for l in range(len(Ws) - 1, -1, -1):
        g[l] = delta.T @ acts[l]
        if l > 0:
            da = delta @ Ws[l]
            delta = da * (zs[l-1] > 0)
    return g

def teacher_net():
    tr = np.random.default_rng(777)
    At = tr.standard_normal((H_TEACHER, D)) / np.sqrt(D)
    Bt = tr.standard_normal((1, H_TEACHER))
    return [At, Bt]

def train(seed, n_train, widths, wd, noise, steps=1500, lr=0.08):
    rng = np.random.default_rng(seed)
    Wt = teacher_net()
    def teacher(X): return forward(Wt, X)
    Xtr = rng.standard_normal((n_train, D)); Ytr = teacher(Xtr) + noise * rng.standard_normal((n_train, 1))
    Xte = rng.standard_normal((2000, D));    Yte = teacher(Xte)
    dims = [D] + list(widths) + [1]
    Ws = [rng.standard_normal((dims[i+1], dims[i])) / np.sqrt(dims[i]) for i in range(len(dims)-1)]
    for _ in range(steps):
        g = grads(Ws, Xtr, Ytr)
        for l in range(len(Ws)): Ws[l] -= lr * (g[l] + wd * Ws[l])
    return dict(Ws=Ws, Xtr=Xtr, Ytr=Ytr, gap=mse(Ws, Xte, Yte))


# ---------------- gauge ops & sharpness ----------------
def imbalance(Ws):
    vals = []
    for l in range(len(Ws) - 1):
        inc = np.sum(Ws[l] * Ws[l], axis=1)         # ||row||^2 of layer l (per hidden unit)
        out = np.sum(Ws[l+1] * Ws[l+1], axis=0)     # ||col||^2 of layer l+1
        vals.append(inc - out)
    v = np.concatenate(vals)
    return float(np.sqrt(np.mean(v * v)))

def attack(Ws, rho, rng):
    Ws = [W.copy() for W in Ws]
    for l in range(len(Ws) - 1):
        al = np.exp(rho * rng.standard_normal(Ws[l].shape[0]))
        Ws[l] = Ws[l] * al[:, None]
        Ws[l+1] = Ws[l+1] / al[None, :]
    return Ws

def balance(Ws):
    Ws = [W.copy() for W in Ws]
    for _ in range(3):                               # a few passes converge to balanced point
        for l in range(len(Ws) - 1):
            inc = np.linalg.norm(Ws[l], axis=1) + 1e-12
            out = np.linalg.norm(Ws[l+1], axis=0) + 1e-12
            al = np.sqrt(out / inc)
            Ws[l] = Ws[l] * al[:, None]; Ws[l+1] = Ws[l+1] / al[None, :]
    return Ws

def sharp(Ws, X, Y, rng, kind="raw", sig=None, m=M):
    L0 = mse(Ws, X, Y); acc = 0.0
    if sig is None: sig = SIG_RAW if kind == "raw" else SIG_ADAPT
    gnorm = np.sqrt(sum(np.sum(W*W) for W in Ws) / sum(W.size for W in Ws))  # RMS weight (decoy)
    for _ in range(m):
        pert = []
        for W in Ws:
            e = rng.standard_normal(W.shape)
            if kind == "raw":    pert.append(sig * e)
            elif kind == "adapt":pert.append(sig * np.abs(W) * e)       # per-coord |w| -> invariant
            elif kind == "decoy":pert.append(sig * gnorm * e)          # global scale -> NOT invariant
        acc += mse([W + p for W, p in zip(Ws, pert)], X, Y) - L0
    return acc / m

def corr(a, b):
    a = np.asarray(a); b = np.asarray(b)
    if np.std(a) < 1e-12 or np.std(b) < 1e-12: return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def build_ensemble(widths, seeds=7):
    cfgs = []
    for s in range(seeds):
        for n in (15, 25, 50, 120, 300):
            cfgs.append((s, n, widths, float(RNG.choice([1e-4, 1e-3, 5e-3])), float(RNG.choice([0.1, 0.2, 0.35]))))
    return [train(*c) for c in cfgs]


def core_protocol(models, rho=1.0, K=15):
    gaps = np.array([m["gap"] for m in models])
    rng = np.random.default_rng(0)
    raw0 = np.array([sharp(m["Ws"], m["Xtr"], m["Ytr"], rng, "raw")   for m in models])
    ad0  = np.array([sharp(m["Ws"], m["Xtr"], m["Ytr"], rng, "adapt") for m in models])
    imb0 = float(np.mean([imbalance(m["Ws"]) for m in models]))
    cr_att, ca_att = [], []
    for k in range(K):
        rc = np.random.default_rng(1000 + k)
        sr = [sharp(attack(m["Ws"], rho, rc), m["Xtr"], m["Ytr"], rc, "raw")   for m in models]
        sa = [sharp(attack(m["Ws"], rho, rc), m["Xtr"], m["Ytr"], rc, "adapt") for m in models]
        cr_att.append(corr(sr, gaps)); ca_att.append(corr(sa, gaps))
    return dict(n=len(models), mean_imbalance=imb0,
                corr_raw_trained=corr(raw0, gaps), corr_adapt_trained=corr(ad0, gaps),
                corr_raw_attacked=float(np.mean(cr_att)), corr_raw_attacked_sd=float(np.std(cr_att)),
                corr_adapt_attacked=float(np.mean(ca_att)), corr_adapt_attacked_sd=float(np.std(ca_att)))


def main():
    out = {}

    # ---- H1: architecture robustness ----
    H1 = {}
    for name, widths in [("2layer_w6", (6,)), ("2layer_w20", (20,)), ("3layer_10_8", (10, 8))]:
        H1[name] = core_protocol(build_ensemble(widths))
        r = H1[name]
        print(f"H1 {name:12s} imb={r['mean_imbalance']:.2f}  raw {r['corr_raw_trained']:+.2f}->{r['corr_raw_attacked']:+.2f}"
              f"   adapt {r['corr_adapt_trained']:+.2f}->{r['corr_adapt_attacked']:+.2f}")
    out["H1_architecture"] = H1

    # base ensemble (2-layer width 10) for H2/H3
    base = build_ensemble((10,))
    gaps = np.array([m["gap"] for m in base])

    # ---- H2: falsifiable bound  (raw vs balanced-representative sharpness) ----
    rng = np.random.default_rng(7)
    pts_imb, pts_delta = [], []
    for m in base:
        Wb = balance(m["Ws"]); Sbal = sharp(Wb, m["Xtr"], m["Ytr"], rng, "raw")
        for rho in (0.0, 0.2, 0.4, 0.6, 0.9, 1.2):
            Wa = attack(m["Ws"], rho, rng)
            Sraw = sharp(Wa, m["Xtr"], m["Ytr"], rng, "raw")
            pts_imb.append(imbalance(Wa))
            pts_delta.append(abs(Sraw - Sbal) / (abs(Sbal) + 1e-12))
    li = np.log10(np.array(pts_imb) + 1e-6); ld = np.log10(np.array(pts_delta) + 1e-6)
    msk = np.isfinite(li) & np.isfinite(ld)
    slope, intercept = np.polyfit(li[msk], ld[msk], 1)
    r2 = corr(li[msk], ld[msk]) ** 2
    out["H2_bound"] = dict(imbalance=pts_imb, rel_discrepancy=pts_delta,
                           loglog_slope=float(slope), loglog_r2=float(r2),
                           note="relative gap |S_raw-S_balanced|/S_balanced vs injected imbalance")
    print(f"H2 bound: log-log slope={slope:+.2f}  R^2={r2:.2f}  (raw-vs-balanced discrepancy tracks imbalance)")

    # ---- H3: invariance is what matters (adaptive vs decoy global-norm) ----
    rng = np.random.default_rng(11)
    raw_t = [sharp(m["Ws"], m["Xtr"], m["Ytr"], rng, "raw")   for m in base]
    ad_t  = [sharp(m["Ws"], m["Xtr"], m["Ytr"], rng, "adapt") for m in base]
    de_t  = [sharp(m["Ws"], m["Xtr"], m["Ytr"], rng, "decoy") for m in base]
    K = 15; cr, ca, cd = [], [], []
    for k in range(K):
        rc = np.random.default_rng(2000 + k)
        cr.append(corr([sharp(attack(m["Ws"], 1.0, rc), m["Xtr"], m["Ytr"], rc, "raw")   for m in base], gaps))
        ca.append(corr([sharp(attack(m["Ws"], 1.0, rc), m["Xtr"], m["Ytr"], rc, "adapt") for m in base], gaps))
        cd.append(corr([sharp(attack(m["Ws"], 1.0, rc), m["Xtr"], m["Ytr"], rc, "decoy") for m in base], gaps))
    out["H3_invariance"] = dict(
        trained=dict(raw=corr(raw_t, gaps), adapt=corr(ad_t, gaps), decoy=corr(de_t, gaps)),
        attacked=dict(raw=float(np.mean(cr)), raw_sd=float(np.std(cr)),
                      adapt=float(np.mean(ca)), adapt_sd=float(np.std(ca)),
                      decoy=float(np.mean(cd)), decoy_sd=float(np.std(cd))))
    h3 = out["H3_invariance"]
    print(f"H3 trained : raw {h3['trained']['raw']:+.2f}  adapt {h3['trained']['adapt']:+.2f}  decoy {h3['trained']['decoy']:+.2f}")
    print(f"H3 attacked: raw {h3['attacked']['raw']:+.2f}  adapt {h3['attacked']['adapt']:+.2f}  decoy {h3['attacked']['decoy']:+.2f}")

    json.dump(out, open(os.path.join(OUT, "HARDEN.json"), "w"), indent=2, default=float)
    print("wrote", os.path.join(OUT, "HARDEN.json"))


if __name__ == "__main__":
    main()
