"""Discovery #4 HARDENING — does the rescue effect break 'connectivity doesn't matter'?

Adds TRUE local extinction (threshold theta) and recolonization only via dispersal, plus
disturbance events that crash patches. This is the regime where classic theory says connectivity
SHOULD matter regionally (dispersal rescues/recolonizes). We map the boundary: at what disturbance
level does regional stability become connectivity-dependent?

Metrics: regional occupancy (mean fraction of patches occupied), regional invariability of total
biomass, and regional persistence (fraction of time total biomass > 0).
UNVERIFIED_HYPOTHESIS; minimal model; not ecological-management advice.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "metacommunity_stability"

R, K, SIGMA = 1.4, 100.0, 0.35
THETA = 1.0          # extinction threshold (biomass below -> locally extinct = 0)
T, BURN, SEEDS = 1500, 500, 200


def adjacency(M, topo, rng):
    A = np.zeros((M, M))
    if topo == "complete":
        A = np.ones((M, M)) - np.eye(M)
    elif topo == "ring":
        for i in range(M):
            A[i, (i-1) % M] = 1; A[i, (i+1) % M] = 1
    elif topo == "star":
        for i in range(1, M):
            A[i, 0] = 1; A[0, i] = 1
    elif topo == "random":
        p = min(1.0, 3.0/(M-1)); U = np.triu(rng.random((M, M)), 1)
        A = ((U+U.T) < p).astype(float); np.fill_diagonal(A, 0)
        for i in np.where(A.sum(1) == 0)[0]:
            j = rng.integers(0, M)
            while j == i: j = rng.integers(0, M)
            A[i, j] = A[j, i] = 1
    deg = A.sum(1, keepdims=True); deg[deg == 0] = 1
    return A/deg


def run_cell(M, d, topo, pdist, seeds=SEEDS, T=T, burn=BURN):
    occ = np.empty(seeds); inv = np.empty(seeds); per = np.empty(seeds)
    for s in range(seeds):
        rng = np.random.default_rng(777*M + hash((topo, round(pdist, 4))) % 9973 + s)
        W = adjacency(M, topo, rng)
        x = np.full(M, float(K))
        occ_t = np.empty(T-burn); X_t = np.empty(T-burn)
        for t in range(T):
            # local growth (only where alive)
            alive = x >= THETA
            x = np.where(alive, x*np.exp(R*(1-x/K) + SIGMA*rng.standard_normal(M)), 0.0)
            # disturbance crashes
            if pdist > 0:
                hit = rng.random(M) < pdist
                x = np.where(hit, x*rng.uniform(0, 0.05, M), x)
            # dispersal (occupied patches emit; can recolonize empty patches)
            if d > 0:
                emig = d*x
                x = x - emig + W.T @ emig
            # apply extinction threshold
            x = np.where(x >= THETA, x, 0.0)
            if t >= burn:
                occ_t[t-burn] = np.mean(x >= THETA)
                X_t[t-burn] = x.sum()
        occ[s] = occ_t.mean()
        per[s] = np.mean(X_t > 0)
        inv[s] = X_t.mean()/(X_t.std()+1e-12) if X_t.std() > 0 else 0.0
    return occ, inv, per


def main():
    t0 = time.time()
    res = {"meta": dict(R=R, K=K, SIGMA=SIGMA, THETA=THETA, T=T, BURN=BURN, SEEDS=SEEDS), "cells": {}}

    def add(tag, M, d, topo, pdist):
        occ, inv, per = run_cell(M, d, topo, pdist)
        key = f"{tag}|M={M}|d={d}|topo={topo}|pdist={pdist}"
        res["cells"][key] = dict(tag=tag, M=M, d=d, topo=topo, pdist=pdist,
                                 occ=occ.tolist(), inv=inv.tolist(), per=per.tolist())
        print(f"  {key}: occ={occ.mean():.3f} inv={inv.mean():.2f} persist={per.mean():.3f}  ({time.time()-t0:.0f}s)")
        (OUT / "META_RESCUE.json").write_text(json.dumps(res))

    DS = [0.0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2, 0.5]
    # H1: dispersal x disturbance (M=16, complete) -> boundary where connectivity starts to matter
    print("== H1: dispersal x disturbance (M=16, complete) ==")
    for pdist in [0.0, 0.02, 0.1]:
        for d in DS:
            add("H1", 16, d, "complete", pdist)
    # H2: under strong disturbance, does TOPOLOGY now matter? (M=16, pdist=0.1)
    print("== H2: topology under disturbance (M=16, pdist=0.1) ==")
    for topo in ["ring", "star", "random"]:
        for d in [0.01, 0.05, 0.2]:
            add("H2", 16, d, topo, 0.1)

    res["meta"]["runtime_s"] = time.time()-t0
    (OUT / "META_RESCUE.json").write_text(json.dumps(res))
    print(f"done in {time.time()-t0:.0f}s -> {OUT/'META_RESCUE.json'}")


if __name__ == "__main__":
    main()
