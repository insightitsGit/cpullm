#!/usr/bin/env python3
"""Tsetlin Machine label-noise robustness — the clauses x s x T interaction (UNVERIFIED_HYPOTHESIS).

Open problem (author-certified, harvested from arXiv:2608.18659 "... a systematic sensitivity analysis
over N, tau, clause multiplicity ... remains future work"): how does the STANDARD Tsetlin Machine's
robustness to LABEL NOISE depend jointly on clause count, specificity s, and vote margin T?

Hypotheses:
  H1  more clauses -> slower accuracy decay as label-noise rate rises (voting averages out noise).
  H2  clauses x s interaction: high s (specific clauses) memorizes noisy examples -> more vulnerable;
      robust region = many clauses + low/moderate s.
  H3  theory check: does label-noise error scale ~ 1/s?

Reference implementation: pyTsetlinMachine (MultiClassTsetlinMachine). Data: binarized sklearn digits
(fast, 10-class, 64 binary features). Clean test set; noise injected only into TRAIN labels.
"""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from pyTsetlinMachine.tm import MultiClassTsetlinMachine

OUT = Path("/home/user/cpullm/output/open_problems/tsetlin_noise")


def data(seed=0, thresh=8):
    d = load_digits()
    X = (d.images.reshape(len(d.images), -1) > thresh).astype(np.uint32)
    y = d.target.astype(np.uint32)
    return train_test_split(X, y, test_size=0.3, random_state=seed, stratify=y)


def add_label_noise(y, eta, seed, n_classes=10):
    if eta <= 0:
        return y
    rng = np.random.default_rng(seed)
    y = y.copy()
    flip = rng.random(len(y)) < eta
    for i in np.nonzero(flip)[0]:
        choices = [c for c in range(n_classes) if c != y[i]]
        y[i] = rng.choice(choices)
    return y.astype(np.uint32)


def fit_eval(Xtr, ytr_noisy, Xte, yte, clauses, T, s, epochs, seed):
    tm = MultiClassTsetlinMachine(int(clauses), float(T), float(s))
    tm.fit(Xtr, ytr_noisy, epochs=epochs)
    return float((tm.predict(Xte) == yte).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()

    noises = [0.0, 0.1, 0.2, 0.3, 0.4]
    clauses_grid = [50, 150, 400, 1000]
    s_grid = [2.0, 5.0, 10.0, 20.0]
    T_base = 15
    seeds = list(range(a.seeds))
    if a.smoke:
        noises = [0.0, 0.3]; clauses_grid = [50, 400]; s_grid = [2.0, 10.0]; seeds = [0]; a.epochs = 10

    t0 = time.time()
    # --- main grid: clauses x s x noise (T = T_base) ---
    grid = []
    for cl in clauses_grid:
        for s in s_grid:
            for eta in noises:
                accs = []
                for sd in seeds:
                    Xtr, Xte, ytr, yte = data(seed=sd)
                    ytr_n = add_label_noise(ytr, eta, seed=1000 + sd)
                    accs.append(fit_eval(Xtr, ytr_n, Xte, yte, cl, T_base, s, a.epochs, sd))
                grid.append(dict(clauses=cl, s=s, T=T_base, eta=eta,
                                 acc=float(np.mean(accs)), sd=float(np.std(accs))))
                print(f"  cl={cl:5d} s={s:4.1f} eta={eta:.1f} -> acc={np.mean(accs):.3f}")

    # --- focused T sweep at fixed clauses=400, s=5 ---
    T_grid = [5, 15, 40, 100]
    tsweep = []
    for T in T_grid:
        for eta in noises:
            accs = []
            for sd in seeds:
                Xtr, Xte, ytr, yte = data(seed=sd)
                ytr_n = add_label_noise(ytr, eta, seed=1000 + sd)
                accs.append(fit_eval(Xtr, ytr_n, Xte, yte, 400, T, 5.0, a.epochs, sd))
            tsweep.append(dict(clauses=400, s=5.0, T=T, eta=eta,
                               acc=float(np.mean(accs)), sd=float(np.std(accs))))
            print(f"  [T] T={T:3d} eta={eta:.1f} -> acc={np.mean(accs):.3f}")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "TSET.json").write_text(json.dumps(dict(
        grid=grid, tsweep=tsweep, epochs=a.epochs, seeds=seeds,
        clauses_grid=clauses_grid, s_grid=s_grid, noises=noises, T_grid=T_grid), indent=1))
    print(f"\nwrote {OUT/'TSET.json'}  ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
