#!/usr/bin/env python3
"""Analyze the Tsetlin label-noise grid: degradation slopes, interactions, 1/s check."""
import json
from pathlib import Path
import numpy as np

OUT = Path("/home/user/cpullm/output/open_problems/tsetlin_noise")
d = json.loads((OUT / "TSET.json").read_text())
grid, tsweep = d["grid"], d["tsweep"]
noises = d["noises"]


def acc(rows, **f):
    return [r["acc"] for r in rows if all(r[k] == v for k, v in f.items())]


def drop(rows, **f):
    """accuracy at eta=0 minus accuracy at eta=max (label-noise sensitivity; lower=more robust)."""
    a0 = acc(rows, eta=0.0, **f); a4 = acc(rows, eta=max(noises), **f)
    return (a0[0] - a4[0]) if a0 and a4 else None


print("=== H1: does MORE CLAUSES slow label-noise decay? (drop over eta 0->0.4, at s=5) ===")
for cl in d["clauses_grid"]:
    print(f"  clauses={cl:5d}: acc@0={acc(grid,eta=0.0,clauses=cl,s=5.0)[0]:.3f} "
          f"acc@0.4={acc(grid,eta=0.4,clauses=cl,s=5.0)[0]:.3f}  drop={drop(grid,clauses=cl,s=5.0):.3f}")

print("\n=== H2: clauses x s interaction -- drop (eta 0->0.4) for each (clauses,s) ===")
hdr = "clauses\\s   " + "".join(f"{s:>8.0f}" for s in d["s_grid"])
print(hdr)
for cl in d["clauses_grid"]:
    row = "".join(f"{drop(grid, clauses=cl, s=s):>8.3f}" if drop(grid, clauses=cl, s=s) is not None else f"{'-':>8}"
                  for s in d["s_grid"])
    print(f"  {cl:7d}   {row}")

print("\n=== clean accuracy (eta=0) for each (clauses,s) ===")
print(hdr)
for cl in d["clauses_grid"]:
    row = "".join(f"{acc(grid,eta=0.0,clauses=cl,s=s)[0]:>8.3f}" for s in d["s_grid"])
    print(f"  {cl:7d}   {row}")

print("\n=== T x noise interaction (drop over eta 0->0.4, clauses=400 s=5) ===")
for T in d["T_grid"]:
    a = [acc(tsweep, T=T, eta=e)[0] for e in noises]
    print(f"  T={T:4d}: " + " ".join(f"{e}:{v:.3f}" for e, v in zip(noises, a)) + f"   drop={a[0]-a[-1]:.3f}")

print("\n=== H3: error vs s at eta=0.4 (clauses=1000) -- test ~1/s ===")
for s in d["s_grid"]:
    a = acc(grid, eta=0.4, clauses=1000, s=s)
    if a:
        print(f"  s={s:5.1f}: err={1-a[0]:.3f}   1/s={1/s:.3f}")
