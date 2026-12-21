"""Hardening Discovery #3 — multi-drug generalization + cross-resistance.

The 2-drug model showed CS-informed cycling's advantage is mostly CS-INDEPENDENT steering
(switching off the resisted drug), because with 2 drugs "exploit Ra's CS to B" and "steer
away from A" are the same move. This generalizes to D drugs, where they can differ:
  - steer: when clone R_i dominates, switch to a RANDOM non-resisted drug (no CS knowledge)
  - cs   : switch to the SPECIFIC drug R_i is collaterally sensitive to (needs CS map)
and adds CROSS-RESISTANCE chi: resistance to drug i also partially protects (kill x (1-chi))
against non-own, non-CS drugs. Hypothesis:
  chi = 0  -> steer ~ cs  (any non-resisted drug kills; CS redundant) [original finding holds]
  chi > 0  -> cs  > steer (only the collaterally-sensitive drug reliably kills; CS informative)

Genotypes: S, R_1..R_D (single-resistant), M (escape, resists all). Writes CS_MULTIDRUG.json.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "amr_collateral_sensitivity"

K = 5_000_000
N0 = 1_000_000
STAND = 10
R0 = 1.0
COST = 0.15
KILL = 2.5
CS_EXTRA = 1.5
MU_RES = 1e-5
MU_ESC = 1e-7           # low escape: the regime where cycling can work
TAU = 15
T = 400
SEEDS = 300
P = 1.0                 # CS repeatability = 1 (best case for CS; isolates steer-vs-CS)

DS = [2, 3, 4]
CHIS = [0.0, 0.3, 0.6, 0.9]


def cs_map(D):
    # R_i (drug i, 1-indexed) is collaterally sensitive to drug (i % D)+1
    return {i: (i % D) + 1 for i in range(1, D + 1)}


def run(protocol, D, chi, seed):
    rng = np.random.default_rng(seed)
    csm = cs_map(D)
    realized = {i: (rng.random() < P) for i in range(1, D + 1)}
    # indices: 0=S, 1..D = R_i, D+1 = M
    M_IDX = D + 1
    n = np.zeros(D + 2)
    n[0] = N0
    for i in range(1, D + 1):
        n[i] = STAND
    nres = np.array([0] + [1] * D + [2])        # cost multiplier
    drug = 1

    def kill_of(g, d):
        if g == M_IDX:
            return 0.0
        if g == 0:
            return KILL                         # S sensitive to all
        i = g                                    # R_i resists drug i
        if d == i:
            return 0.0
        if d == csm[i] and realized[i]:
            return KILL + CS_EXTRA               # collaterally sensitive: extra, no cross-protection
        return KILL * (1.0 - chi)                # cross-resistance partial protection

    for t in range(T):
        if t % TAU == 0:
            if protocol == "mono":
                drug = 1
            elif protocol == "random":
                drug = int(rng.integers(1, D + 1))
            else:
                # dominant single-resistant clone
                res_counts = n[1:D + 1]
                i_dom = int(np.argmax(res_counts)) + 1
                if n[i_dom] > n[0] * 0.01:
                    if protocol == "steer":
                        choices = [d for d in range(1, D + 1) if d != i_dom]
                        drug = int(rng.choice(choices))
                    elif protocol == "cs":
                        drug = csm[i_dom]
                else:
                    drug = 1
        N = n.sum()
        if N < 1:
            n[:] = 0
            break
        dens = max(0.0, 1.0 - N / K)
        nxt = np.zeros(D + 2)
        for g in range(D + 2):
            if n[g] > 0:
                lam = R0 * dens - COST * nres[g] - kill_of(g, drug)
                nxt[g] = n[g] * np.exp(lam)
        # mutation S -> R_i
        out = nxt[0] * MU_RES
        for i in range(1, D + 1):
            nxt[i] += out
        nxt[0] -= D * out
        # escape R_i -> M
        for i in range(1, D + 1):
            esc = nxt[i] * MU_ESC
            nxt[M_IDX] += esc; nxt[i] -= esc
        nxt = np.clip(nxt, 0, None)
        n = rng.poisson(np.minimum(nxt, 1e9)).astype(float)
    return bool(n.sum() < 1)


def main():
    t0 = time.time()
    meta = dict(K=K, N0=N0, R0=R0, cost=COST, kill=KILL, cs_extra=CS_EXTRA, mu_res=MU_RES,
                mu_esc=MU_ESC, tau=TAU, T=T, seeds=SEEDS, p=P, Ds=DS, chis=CHIS,
                protocols=["mono", "random", "steer", "cs"])
    results = []
    outp = OUT / "CS_MULTIDRUG.json"
    total = len(DS) * len(CHIS)
    done = 0
    for D in DS:
        for chi in CHIS:
            cell = {}
            for proto in ("mono", "random", "steer", "cs"):
                cured = [run(proto, D, chi, 5000 + s) for s in range(SEEDS)]
                cell[proto] = dict(cure_rate=float(np.mean(cured)),
                                   cured_seeds=[int(c) for c in cured])
            results.append(dict(D=D, chi=chi, **cell))
            done += 1
            json.dump(dict(meta=meta, results=results), open(outp, "w"), indent=1)
            gap = cell["cs"]["cure_rate"] - cell["steer"]["cure_rate"]
            print(f"[{done}/{total}] D={D} chi={chi}: mono={cell['mono']['cure_rate']:.2f} "
                  f"random={cell['random']['cure_rate']:.2f} steer={cell['steer']['cure_rate']:.2f} "
                  f"cs={cell['cs']['cure_rate']:.2f} | cs-steer={gap:+.2f} ({time.time()-t0:.0f}s)", flush=True)
    print(f"DONE {total} cells in {time.time()-t0:.0f}s -> {outp}", flush=True)


if __name__ == "__main__":
    main()
