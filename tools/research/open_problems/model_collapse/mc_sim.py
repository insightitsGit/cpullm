"""Discovery #5 (hot topic) — is AI model collapse inevitable?

Resolves a live, messy split:
  - Shumailov 2024 (Nature): recursively training on synthetic data and REPLACING real data -> collapse.
  - Gerstgrasser 2024 / ICML 2025: ACCUMULATING real + synthetic data avoids collapse.
  - Dohmatob (ICLR 2025) / Barzilai & Shamir: even small synthetic fractions hurt; accumulation may
    only DELAY collapse.

Canonical minimal testbed (Shumailov's own analysis): iterative distribution re-estimation of a
1-D Gaussian. True dist N(0,1). Each generation fits a Gaussian (MLE) to a training set built from
real and/or synthetic samples, then the NEXT generation samples from that fit. "Collapse" is exact:
variance -> 0 and Wasserstein-2 distance to the truth drifts without bound. W2(N(m,s^2),N(0,1)) =
sqrt(m^2 + (s-1)^2).

Protocols isolate the controlling variable (the trajectory of REAL data):
  replace            : gen t trains on N fresh synthetic from model_{t-1} (real count 0).
  fixed_frac(g)      : gen t trains on g*N FRESH real + (1-g)*N synthetic (real fraction constant g).
  accum_gerst        : keep n0 real forever; each gen ADD N synthetic to the pool; fit on the pool
                       (real COUNT fixed, real FRACTION -> 0). [Gerstgrasser-style accumulation]
  accum_real(g)      : each gen ADD g*N fresh real AND (1-g)*N synthetic to the pool; fit on pool
                       (real count grows; real fraction -> g).

UNVERIFIED_HYPOTHESIS; minimal model; not a claim about any specific production system.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
OUT.mkdir(parents=True, exist_ok=True)

N = 200          # training samples per generation
G = 300          # generations
SEEDS = 200
MIN_S = 1e-6     # numerical floor on sd


def w2(m, s):
    return np.sqrt(m * m + (s - 1.0) ** 2)


def fit(samples):
    m = float(np.mean(samples)); s = float(np.std(samples))
    return m, max(s, MIN_S)


def run_trace(protocol, gamma, seed, n=None):
    """Return per-generation (sd, w2) arrays for one seed."""
    n = n or N
    rng = np.random.default_rng(seed)
    m, s = 0.0, 1.0                      # start at truth
    sds = np.empty(G); ws = np.empty(G)
    pool = None                          # for accumulate protocols
    if protocol in ("accum_gerst", "accum_real"):
        pool = rng.standard_normal(n)    # n0 = n real, kept forever
        m, s = fit(pool)
    for t in range(G):
        if protocol == "replace":
            data = m + s * rng.standard_normal(n) if t > 0 else rng.standard_normal(n)
        elif protocol == "fixed_frac":
            nr = int(round(gamma * n)); ns = n - nr
            real = rng.standard_normal(nr)
            syn = m + s * rng.standard_normal(ns)
            data = np.concatenate([real, syn])
        elif protocol == "accum_gerst":
            syn = m + s * rng.standard_normal(n)
            pool = np.concatenate([pool, syn])
            data = pool
        elif protocol == "accum_real":
            nr = int(round(gamma * n)); ns = n - nr
            real = rng.standard_normal(nr)
            syn = m + s * rng.standard_normal(ns)
            pool = np.concatenate([pool, real, syn])
            data = pool
        else:
            raise ValueError(protocol)
        m, s = fit(data)
        sds[t] = s; ws[t] = w2(m, s)
    return sds, ws


def run_cell(protocol, gamma=None, seeds=SEEDS, n=None):
    SD = np.empty((seeds, G)); W = np.empty((seeds, G))
    for i in range(seeds):
        sd, ws = run_trace(protocol, gamma, seed=20000 + (hash((protocol, gamma, n)) % 9973) + i, n=n)
        SD[i] = sd; W[i] = ws
    return SD, W


def main():
    t0 = time.time()
    res = {"meta": dict(N=N, G=G, SEEDS=SEEDS), "cells": {}}

    def add(key, protocol, gamma=None, n=None):
        SD, W = run_cell(protocol, gamma, n=n)
        ss = slice(G - 50, G)                      # steady-state = last 50 generations
        res["cells"][key] = dict(protocol=protocol, gamma=gamma, n=n or N,
                                 sd_mean=SD.mean(0).tolist(), sd_final=SD[:, -1].tolist(),
                                 w2_mean=W.mean(0).tolist(), w2_final=W[:, -1].tolist(),
                                 w2_steady=float(W[:, ss].mean()), sd_steady=float(SD[:, ss].mean()))
        print(f"  {key}: sd_final={SD[:,-1].mean():.4f} w2_final={W[:,-1].mean():.4f} "
              f"w2_steady={W[:,ss].mean():.4f}  ({time.time()-t0:.0f}s)")
        (OUT / "MC.json").write_text(json.dumps(res))

    print("== core protocols ==")
    add("replace", "replace")
    add("accum_gerst", "accum_gerst")
    print("== fixed real-fraction sweep (knife-edge at g=0?) ==")
    for g in [0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]:
        add(f"fixed_frac|g={g}", "fixed_frac", g)
    print("== accumulate variants sweep (does accumulation only delay?) ==")
    for g in [0.0, 0.05, 0.1, 0.25]:
        add(f"accum_real|g={g}", "accum_real", g)
    print("== scaling test: residual error ~ 1/(N*gamma)? ==")
    for nn in [100, 200, 400, 800]:
        for g in [0.05, 0.2]:
            add(f"scale|N={nn}|g={g}", "fixed_frac", g, n=nn)

    res["meta"]["runtime_s"] = time.time() - t0
    (OUT / "MC.json").write_text(json.dumps(res))
    print(f"done in {time.time()-t0:.0f}s -> {OUT/'MC.json'}")


if __name__ == "__main__":
    main()
