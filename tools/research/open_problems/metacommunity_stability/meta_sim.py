"""Discovery #4 — metacommunity stability: portfolio (patch count) vs connectivity.

Adjudicates a live split:
  - classic spatial-insurance theory (Mouquet & Loreau): dispersal connectivity matters,
    stability is hump-shaped in dispersal;
  - Suzuki & Economo 2024 (Am Nat) + PNAS 2024 grassland: metacommunity-scale stability is
    ~insensitive to connectivity/topology; the number of patches is what matters.

Minimal model: discrete-time stochastic Ricker metapopulation on M patches, coupled by dispersal
of rate d over a network (complete / ring / star / random), driven by temporally-white,
spatially-correlated (rho) environmental noise. We measure LOCAL invariability (mean over patches
of per-patch mean/sd) and REGIONAL invariability (mean/sd of summed biomass).

UNVERIFIED_HYPOTHESIS; minimal model; not ecological-management advice.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "metacommunity_stability"
OUT.mkdir(parents=True, exist_ok=True)

# ---- model parameters (calibrated for persistent, stationary fluctuations) ----
R = 1.4          # Ricker intrinsic rate (stable monotone return, below period-doubling)
K = 100.0        # carrying capacity per patch
SIGMA = 0.35     # environmental noise sd (log-scale)
T = 1200         # total steps
BURN = 400       # burn-in discarded
SEEDS = 200


def adjacency(M: int, topo: str, rng: np.random.Generator) -> np.ndarray:
    """Row-stochastic dispersal weight matrix W (W[i,j] = fraction of i's emigrants going to j)."""
    A = np.zeros((M, M))
    if M == 1:
        return A
    if topo == "complete":
        A = np.ones((M, M)) - np.eye(M)
    elif topo == "ring":
        for i in range(M):
            A[i, (i - 1) % M] = 1; A[i, (i + 1) % M] = 1
    elif topo == "star":
        # hub = patch 0
        for i in range(1, M):
            A[i, 0] = 1; A[0, i] = 1
    elif topo == "random":
        # Erdos-Renyi with mean degree ~3, forced connected-ish
        p = min(1.0, 3.0 / (M - 1))
        U = rng.random((M, M)); U = np.triu(U, 1)
        A = ((U + U.T) < p).astype(float); np.fill_diagonal(A, 0)
        # ensure no isolated patch: link any isolate to a random other
        deg = A.sum(1)
        for i in np.where(deg == 0)[0]:
            j = rng.integers(0, M)
            while j == i: j = rng.integers(0, M)
            A[i, j] = 1; A[j, i] = 1
    else:
        raise ValueError(topo)
    deg = A.sum(1, keepdims=True); deg[deg == 0] = 1
    return A / deg  # row-stochastic


def noise_chol(M: int, rho: float) -> np.ndarray:
    Sig = (1 - rho) * np.eye(M) + rho * np.ones((M, M))
    return np.linalg.cholesky(Sig)


def run_cell(M, d, topo, rho, seeds=SEEDS, T=T, burn=BURN):
    """Return per-seed (local_invar, regional_invar) arrays."""
    loc = np.empty(seeds); reg = np.empty(seeds)
    for s in range(seeds):
        rng = np.random.default_rng(10_000 * M + hash((topo, round(rho, 3))) % 9973 + s)
        W = adjacency(M, topo, rng)
        L = noise_chol(M, rho)
        x = np.full(M, K)
        series = np.empty((T - burn, M))
        for t in range(T):
            eps = L @ rng.standard_normal(M)
            x = x * np.exp(R * (1 - x / K) + SIGMA * eps)
            if d > 0 and M > 1:
                emig = d * x
                x = x - emig + W.T @ emig   # redistribute emigrants along network
            x = np.maximum(x, 1e-9)
            if t >= burn:
                series[t - burn] = x
        # invariability = mean/sd (temporal)
        mu = series.mean(0); sd = series.std(0) + 1e-12
        loc[s] = np.mean(mu / sd)                       # local: avg per-patch invariability
        X = series.sum(1)
        reg[s] = X.mean() / (X.std() + 1e-12)           # regional: invariability of total biomass
    return loc, reg


def main():
    t0 = time.time()
    results = {"meta": dict(R=R, K=K, SIGMA=SIGMA, T=T, BURN=BURN, SEEDS=SEEDS), "cells": {}}

    def add(tag, M, d, topo, rho):
        loc, reg = run_cell(M, d, topo, rho)
        key = f"{tag}|M={M}|d={d}|topo={topo}|rho={rho}"
        results["cells"][key] = dict(tag=tag, M=M, d=d, topo=topo, rho=rho,
                                     local=loc.tolist(), regional=reg.tolist())
        print(f"  {key}: local={loc.mean():.3f} regional={reg.mean():.3f}  ({time.time()-t0:.0f}s)")
        (OUT / "META.json").write_text(json.dumps(results))  # incremental save

    DS = [0.0, 0.002, 0.01, 0.05, 0.2, 0.5]
    TOPOS = ["complete", "ring", "star", "random"]

    # Experiment A: connectivity (in)sensitivity at fixed M, rho=0
    print("== Experiment A: dispersal x topology (M=16, rho=0) ==")
    for topo in TOPOS:
        for d in DS:
            add("A", 16, d, topo, 0.0)

    # Experiment B: portfolio effect in number of patches (fixed d, topo, rho=0)
    print("== Experiment B: number of patches (d=0.05, complete, rho=0) ==")
    for M in [2, 4, 8, 16, 32, 64]:
        add("B", M, 0.05, "complete", 0.0)

    # Experiment C: environmental correlation turns dispersal into a liability (M=16, complete)
    print("== Experiment C: dispersal x environmental correlation (M=16, complete) ==")
    for rho in [0.0, 0.5, 0.9]:
        for d in DS:
            add("C", 16, d, "complete", rho)

    results["meta"]["runtime_s"] = time.time() - t0
    (OUT / "META.json").write_text(json.dumps(results))
    print(f"done in {time.time()-t0:.0f}s -> {OUT/'META.json'}")


if __name__ == "__main__":
    main()
