"""Discovery #5 HARDENING (H1): does the knife-edge survive a MULTIMODAL distribution?

Truth = 2-component 1D Gaussian mixture (modes at -2 and +2). Collapse here is vivid: a mode loses
weight / the two modes merge (rare events vanish). Each generation fits a 2-component GMM (hand EM),
samples N, and the next generation learns from those samples. Protocols: replace / fixed_frac(gamma)
/ accumulate. Metrics: mode separation |mu_hi - mu_lo| (truth = 4) and the smaller component weight
(truth = 0.5); both -> 0 under collapse.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
SEP_TRUE = 4.0
MODES = np.array([-2.0, 2.0]); SD_TRUE = 0.5


def sample_truth(n, rng):
    z = rng.integers(0, 2, n)
    return MODES[z] + SD_TRUE * rng.standard_normal(n)


def em2(x, iters=40):
    """Fit 2-component 1D GMM. Returns (w, mu, sd) arrays of length 2."""
    rng = np.random.default_rng(0)
    mu = np.array([np.percentile(x, 25), np.percentile(x, 75)], float)
    if mu[0] == mu[1]:
        mu = mu + np.array([-0.5, 0.5])
    sd = np.array([x.std() + 1e-3] * 2); w = np.array([0.5, 0.5])
    for _ in range(iters):
        p = np.stack([w[k] * np.exp(-0.5 * ((x - mu[k]) / sd[k]) ** 2) / (sd[k] + 1e-12) for k in range(2)])
        p += 1e-300; r = p / p.sum(0)
        Nk = r.sum(1) + 1e-9
        w = Nk / len(x)
        mu = (r * x).sum(1) / Nk
        sd = np.sqrt((r * (x - mu[:, None]) ** 2).sum(1) / Nk) + 1e-3
    return w, mu, sd


def sample_gmm(w, mu, sd, n, rng):
    z = (rng.random(n) > w[0]).astype(int)
    return mu[z] + sd[z] * rng.standard_normal(n)


def run_cell(protocol, gamma, G=150, N=300, seeds=60):
    SEP = np.empty((seeds, G)); MINW = np.empty((seeds, G))
    for i in range(seeds):
        rng = np.random.default_rng(40000 + (hash((protocol, gamma)) % 9973) + i)
        pool = sample_truth(N, rng)
        w, mu, sd = em2(pool)
        for t in range(G):
            if protocol == "replace":
                data = sample_gmm(w, mu, sd, N, rng)
            elif protocol == "fixed_frac":
                nr = int(round(gamma * N))
                data = np.concatenate([sample_truth(nr, rng), sample_gmm(w, mu, sd, N - nr, rng)])
            elif protocol == "accum_gerst":
                pool = np.concatenate([pool, sample_gmm(w, mu, sd, N, rng)]); data = pool
            w, mu, sd = em2(data)
            SEP[i, t] = abs(mu[1] - mu[0]); MINW[i, t] = min(w)
    ss = slice(G - 30, G)
    return dict(sep_steady=float(SEP[:, ss].mean()), minw_steady=float(MINW[:, ss].mean()),
                sep_mean=SEP.mean(0)[::max(1, G // 120)].tolist(),
                minw_mean=MINW.mean(0)[::max(1, G // 120)].tolist())


def main():
    t0 = time.time(); res = {"meta": dict(sep_true=SEP_TRUE, minw_true=0.5), "cells": {}}

    def add(key, protocol, gamma=None):
        res["cells"][key] = run_cell(protocol, gamma)
        c = res["cells"][key]
        print(f"  {key}: separation={c['sep_steady']:.3f}/4.0  min_weight={c['minw_steady']:.3f}/0.5  ({time.time()-t0:.0f}s)")
        (OUT / "MC_GMM.json").write_text(json.dumps(res))

    print("== multimodal collapse: mode separation & minority-mode weight ==")
    add("replace", "replace")
    for g in [0.0, 0.02, 0.05, 0.1, 0.2]:
        add(f"fixed_frac|g={g}", "fixed_frac", g)
    add("accum_gerst", "accum_gerst")

    res["runtime_s"] = time.time() - t0
    (OUT / "MC_GMM.json").write_text(json.dumps(res))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
