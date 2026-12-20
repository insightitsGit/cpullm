"""Combined-method discovery #2 (stage G) — behavioral-protection interaction in epidemics.

Grounded, cited base relations (frontier_epidemic_threshold_scan_net):
  - adaptive nature of social contacts  -> higher epidemic threshold   [arXiv:2410.21344]
  - awareness diffusion / self-protection -> higher epidemic threshold  [arXiv:1608.01038]
The engine produced BOTH "effects compound" (#6,#29,#38) and "gains overlap / are offset"
(#16,#34) framings — the corpus is split on the interaction SIGN.

LLM-sharpened, falsifiable prediction (the open part):
  H1: the two behavioral protections interact NON-additively on epidemic burden.
      Direction (synergy vs redundancy) is what the simulation resolves.
  H0: their effects are additive (no interaction) on the chosen protection scale.

Model (single clean adaptive-SIS on a network, so both knobs live in one model):
  - Network: Erdos-Renyi, N nodes, mean degree K. State 0=S, 1=I. Recovery prob GAMMA/step.
  - Knob A = AWARENESS alpha in [0,1]: transmission prob per active contact is
        beta_eff = beta * (1 - alpha * rho),   rho = current global prevalence
    (prevalence-driven self-protection; Granell-style global awareness).
  - Knob B = REWIRING w in [0,1]: for each active S-I edge, with prob w the susceptible
    cuts the link to the infected node and reconnects to a random susceptible
    (adaptive social distancing). Static network at w=0.
  - Outcome = stationary prevalence I_stat (mean over a late window), seed-averaged.
    "Protection" = reduction in I_stat vs the no-intervention baseline.

Factorial over alpha x w (graded), >=8 seeds, paired by seed (same initial graph+seeding
per seed across all cells). Writes EPI.json incrementally.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "epidemic_interaction"
OUT.mkdir(parents=True, exist_ok=True)

N, K = 1500, 10          # nodes, mean degree
GAMMA = 0.1              # recovery prob / step
BETA = 0.03              # per-contact transmission prob / step (~3x static threshold gamma/K=0.01)
STEPS = 1600
BURN = 1300              # stationary window = [BURN, STEPS)
I0 = 0.05               # initial infected fraction
ALPHAS = [0.0, 0.4, 0.8]
WS = [0.0, 0.1, 0.25]            # 0.25 ~ comparable potency to awareness, below the ~0.3 extinction cliff
SEEDS = list(range(10))


def er_edges(n, k, rng):
    # Erdos-Renyi G(n, p) with mean degree k, as an (E,2) int array (u<v, simple).
    p = k / (n - 1)
    # sample upper triangle efficiently
    iu, ju = np.triu_indices(n, k=1)
    mask = rng.random(iu.shape[0]) < p
    e = np.stack([iu[mask], ju[mask]], axis=1).astype(np.int64)
    return e


def run_cell(alpha, w, seed):
    rng = np.random.default_rng(10_000 + seed)        # graph+seeding identical across cells
    edges = er_edges(N, K, rng)
    state = np.zeros(N, dtype=np.int8)
    init_inf = rng.choice(N, size=int(I0 * N), replace=False)
    state[init_inf] = 1
    step_rng = np.random.default_rng(90_000 + seed + 7919 * int(1000 * alpha) + 104729 * int(1000 * w))
    hist = []
    for t in range(STEPS):
        rho = state.mean()
        if rho == 0.0:
            hist.append(0.0)
            continue
        u = edges[:, 0]; v = edges[:, 1]
        su, sv = state[u], state[v]
        active = su != sv                              # S-I edges
        ai = np.where(active)[0]
        # susceptible endpoint of each active edge
        s_is_u = su[ai] == 0
        s_node = np.where(s_is_u, u[ai], v[ai])        # the S endpoint
        i_node = np.where(s_is_u, v[ai], u[ai])        # the I endpoint
        beta_eff = BETA * (1.0 - alpha * rho)
        # transmission
        trans = step_rng.random(ai.shape[0]) < beta_eff
        newly = np.unique(s_node[trans])
        # recovery (applied to currently infected)
        inf_idx = np.where(state == 1)[0]
        rec = inf_idx[step_rng.random(inf_idx.shape[0]) < GAMMA]
        # rewiring on active edges: S cuts link to I, connects to a random S
        if w > 0.0 and ai.shape[0] > 0:
            do_rw = step_rng.random(ai.shape[0]) < w
            rwe = ai[do_rw]
            if rwe.shape[0] > 0:
                s_keep = s_node[do_rw]
                sus_pool = np.where(state == 0)[0]
                if sus_pool.shape[0] > 1:
                    new_partner = sus_pool[step_rng.integers(0, sus_pool.shape[0], size=rwe.shape[0])]
                    # avoid self-loop: where new==s_keep, leave edge as-is
                    ok = new_partner != s_keep
                    lo = np.minimum(s_keep, new_partner)
                    hi = np.maximum(s_keep, new_partner)
                    edges[rwe[ok], 0] = lo[ok]
                    edges[rwe[ok], 1] = hi[ok]
        # apply state updates
        state[newly] = 1
        state[rec] = 0
        hist.append(float(state.mean()))
    hist = np.array(hist)
    return float(hist[BURN:].mean())


def main():
    t0 = time.time()
    meta = dict(model="adaptive-SIS", N=N, K=K, gamma=GAMMA, beta=BETA, steps=STEPS,
                burn=BURN, i0=I0, alphas=ALPHAS, ws=WS, seeds=SEEDS,
                awareness="beta*(1-alpha*rho)", rewiring="S cuts S-I edge, reconnects to random S",
                outcome="stationary prevalence I_stat", paired_by_seed=True)
    results = []
    outp = OUT / "EPI.json"
    total = len(ALPHAS) * len(WS) * len(SEEDS)
    done = 0
    for alpha in ALPHAS:
        for w in WS:
            for seed in SEEDS:
                istat = run_cell(alpha, w, seed)
                results.append(dict(alpha=alpha, w=w, seed=seed, istat=istat))
                done += 1
                json.dump(dict(meta=meta, results=results), open(outp, "w"), indent=1)
            cell = [r["istat"] for r in results if r["alpha"] == alpha and r["w"] == w]
            print(f"[{done}/{total}] alpha={alpha} w={w}  I_stat={np.mean(cell):.4f}"
                  f" ({time.time()-t0:.0f}s)", flush=True)
    print(f"DONE {total} runs in {time.time()-t0:.0f}s -> {outp}", flush=True)


if __name__ == "__main__":
    main()
