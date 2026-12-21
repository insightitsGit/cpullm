"""Discovery #5 HARDENING (Gaussian-based): does the knife-edge survive sampling BIAS and long horizons?

H2 (decisive): add biased resampling -- synthetic drawn with sd = kappa * s (kappa<1 = temperature /
     mode-seeking / variance deflation). Does a POSITIVE critical real-fraction gamma* appear, or is
     the knife-edge still at gamma=0 (just a worse plateau)?
H3: run accumulation and a fixed fraction to 2000 generations -- does 'accumulate' only DELAY collapse?

UNVERIFIED_HYPOTHESIS; minimal model; not a claim about any deployed system.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
MIN_S = 1e-6


def fit(x):
    return float(np.mean(x)), max(float(np.std(x)), MIN_S)


def w2(m, s):
    return np.sqrt(m * m + (s - 1.0) ** 2)


def run_trace(protocol, gamma, seed, G, N, kappa=1.0):
    rng = np.random.default_rng(seed)
    m, s = 0.0, 1.0
    pool = None
    if protocol in ("accum_gerst",):
        pool = rng.standard_normal(N); m, s = fit(pool)
    sds = np.empty(G); ws = np.empty(G)
    for t in range(G):
        if protocol == "fixed_frac":
            nr = int(round(gamma * N)); ns = N - nr
            data = np.concatenate([rng.standard_normal(nr), m + kappa * s * rng.standard_normal(ns)])
        elif protocol == "accum_gerst":
            syn = m + kappa * s * rng.standard_normal(N)
            pool = np.concatenate([pool, syn]); data = pool
        else:
            raise ValueError(protocol)
        m, s = fit(data)
        sds[t] = s; ws[t] = w2(m, s)
    return sds, ws


def cell(protocol, gamma, G, N, kappa=1.0, seeds=200):
    SD = np.empty((seeds, G)); W = np.empty((seeds, G))
    for i in range(seeds):
        sd, ws = run_trace(protocol, gamma, 30000 + (hash((protocol, gamma, kappa)) % 9973) + i, G, N, kappa)
        SD[i] = sd; W[i] = ws
    ss = slice(G - 50, G)
    return dict(sd_steady=float(SD[:, ss].mean()), w2_steady=float(W[:, ss].mean()),
                sd_final=float(SD[:, -1].mean()), w2_final=float(W[:, -1].mean()),
                rising=float(W.mean(0)[-1] - W.mean(0)[G // 2]),
                sd_mean=SD.mean(0)[::max(1, G // 150)].tolist())


def main():
    t0 = time.time(); res = {"cells": {}}

    def add(key, **kw):
        res["cells"][key] = cell(**kw)
        c = res["cells"][key]
        print(f"  {key}: sd_steady={c['sd_steady']:.3f} w2_steady={c['w2_steady']:.3f} rising={c['rising']:+.4f} ({time.time()-t0:.0f}s)")
        (OUT / "MC_HARDEN.json").write_text(json.dumps(res))

    print("== H2: sampling bias (kappa) x real fraction gamma -- does a critical gamma* appear? ==")
    GAMMAS = [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5]
    for kappa in [1.0, 0.95, 0.90, 0.80]:
        for g in GAMMAS:
            add(f"bias|kappa={kappa}|g={g}", protocol="fixed_frac", gamma=g, G=300, N=200, kappa=kappa)

    print("== H3: long horizon (G=2000) -- does accumulation only delay? ==")
    add("long|accum_gerst", protocol="accum_gerst", gamma=None, G=2000, N=200, seeds=60)
    add("long|fixed_g=0.05", protocol="fixed_frac", gamma=0.05, G=2000, N=200, seeds=60)
    add("long|replace", protocol="fixed_frac", gamma=0.0, G=2000, N=200, seeds=60)

    res["runtime_s"] = time.time() - t0
    (OUT / "MC_HARDEN.json").write_text(json.dumps(res))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
