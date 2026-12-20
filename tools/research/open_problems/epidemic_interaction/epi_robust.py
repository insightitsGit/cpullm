"""Robustness suite for Discovery #2 (awareness x rewiring synergy).

Generalizes the adaptive-SIS model to:
  - network type: Erdos-Renyi (ER) or Barabasi-Albert scale-free (BA)
  - dynamics:     SIS (stationary prevalence) or SIR (final attack rate)
  - size N (finite-size check)
and runs the alpha x w factorial for each condition, paired by seed.

Mechanisms (identical to epi_sim.py):
  awareness alpha: beta_eff = beta * (1 - alpha * rho), rho = current infected fraction
  rewiring   w:    each active S-I edge, w.p. w the S endpoint cuts it and reconnects to a random S

Writes EPI_ROBUST.json. Pure numpy, CPU.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "epidemic_interaction"

GAMMA = 0.1
ALPHAS = [0.0, 0.4, 0.8]
WS = [0.0, 0.1, 0.25]
SEEDS = list(range(10))


def er_edges(n, k, rng):
    p = k / (n - 1)
    iu, ju = np.triu_indices(n, k=1)
    mask = rng.random(iu.shape[0]) < p
    return np.stack([iu[mask], ju[mask]], axis=1).astype(np.int64)


def ba_edges(n, m, rng):
    # Barabasi-Albert preferential attachment, mean degree ~ 2m
    targets = list(range(m))
    repeated = list(range(m))           # degree-proportional sampling bag
    E = []
    for new in range(m, n):
        chosen = set()
        while len(chosen) < m:
            chosen.add(repeated[rng.integers(0, len(repeated))])
        for t in chosen:
            E.append((min(new, t), max(new, t)))
        repeated.extend(chosen)
        repeated.extend([new] * m)
    return np.array(E, dtype=np.int64)


def make_net(net, n, k, rng):
    return er_edges(n, k, rng) if net == "ER" else ba_edges(n, max(1, k // 2), rng)


def run_cell(net, dyn, n, k, beta, steps, burn, alpha, w, seed):
    rng = np.random.default_rng(10_000 + seed)
    edges = make_net(net, n, k, rng)
    state = np.zeros(n, dtype=np.int8)          # 0=S,1=I,2=R
    init = rng.choice(n, size=max(1, int(0.05 * n)), replace=False)
    state[init] = 1
    srng = np.random.default_rng(90_000 + seed + 7919 * int(1e3 * alpha) + 104729 * int(1e3 * w)
                                 + 1299709 * (0 if net == "ER" else 1) + 15485863 * (0 if dyn == "SIS" else 1))
    hist = []
    ever = np.zeros(n, dtype=bool); ever[init] = True
    for t in range(steps):
        inf = state == 1
        ninf = int(inf.sum())
        if ninf == 0:
            hist.append(0.0)
            if dyn == "SIR":
                break
            continue
        rho = ninf / n
        u, v = edges[:, 0], edges[:, 1]
        su, sv = state[u], state[v]
        # active S-I edge: one endpoint S(0), other I(1)
        active = ((su == 0) & (sv == 1)) | ((su == 1) & (sv == 0))
        ai = np.where(active)[0]
        s_is_u = su[ai] == 0
        s_node = np.where(s_is_u, u[ai], v[ai])
        beta_eff = beta * (1.0 - alpha * rho)
        trans = srng.random(ai.shape[0]) < beta_eff
        newly = np.unique(s_node[trans])
        inf_idx = np.where(inf)[0]
        rec = inf_idx[srng.random(inf_idx.shape[0]) < GAMMA]
        if w > 0.0 and ai.shape[0] > 0:
            do = srng.random(ai.shape[0]) < w
            rwe = ai[do]
            if rwe.shape[0] > 0:
                s_keep = s_node[do]
                pool = np.where(state == 0)[0]
                if pool.shape[0] > 1:
                    np_ = pool[srng.integers(0, pool.shape[0], size=rwe.shape[0])]
                    ok = np_ != s_keep
                    lo = np.minimum(s_keep, np_); hi = np.maximum(s_keep, np_)
                    edges[rwe[ok], 0] = lo[ok]; edges[rwe[ok], 1] = hi[ok]
        state[newly] = 1; ever[newly] = True
        state[rec] = 0 if dyn == "SIS" else 2
        hist.append(float((state == 1).sum()) / n)
    if dyn == "SIS":
        h = np.array(hist)
        return float(h[burn:].mean()) if h.shape[0] > burn else float(h.mean())
    else:
        return float(ever.mean())           # attack rate


def factorial(net, dyn, n, k, beta, steps, burn):
    rows = []
    for a in ALPHAS:
        for w in WS:
            for s in SEEDS:
                y = run_cell(net, dyn, n, k, beta, steps, burn, a, w, s)
                rows.append(dict(alpha=a, w=w, seed=s, y=y))
    return rows


# conditions: (name, net, dyn, N, K, beta, steps, burn)
CONDS = [
    ("ER_SIS_N1500", "ER", "SIS", 1500, 10, 0.03, 1600, 1300),
    ("BA_SIS_N1500", "BA", "SIS", 1500, 10, 0.025, 1600, 1300),
    ("ER_SIR_N1500", "ER", "SIR", 1500, 10, 0.015, 1200, 0),
    ("BA_SIR_N1500", "BA", "SIR", 1500, 10, 0.015, 1200, 0),
    ("ER_SIS_N3000", "ER", "SIS", 3000, 10, 0.03, 1600, 1300),
]


def main():
    t0 = time.time()
    out = {}
    outp = OUT / "EPI_ROBUST.json"
    for (name, net, dyn, n, k, beta, steps, burn) in CONDS:
        rows = factorial(net, dyn, n, k, beta, steps, burn)
        out[name] = dict(meta=dict(net=net, dyn=dyn, N=n, K=k, beta=beta, gamma=GAMMA,
                                   steps=steps, burn=burn, alphas=ALPHAS, ws=WS, seeds=SEEDS,
                                   outcome="stationary prevalence" if dyn == "SIS" else "attack rate"),
                         results=rows)
        json.dump(out, open(outp, "w"), indent=1)
        base = np.mean([r["y"] for r in rows if r["alpha"] == 0 and r["w"] == 0])
        strong = np.mean([r["y"] for r in rows if r["alpha"] == ALPHAS[-1] and r["w"] == WS[-1]])
        print(f"{name}: baseline={base:.3f} strong-corner={strong:.3f} ({time.time()-t0:.0f}s)", flush=True)
    print(f"DONE -> {outp} ({time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
