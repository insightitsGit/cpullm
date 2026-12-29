#!/usr/bin/env python3
"""Figure: Tsetlin label-noise robustness — T x noise curves + clauses x s robustness heatmap."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path("/home/user/cpullm/output/open_problems/tsetlin_noise")
d = json.loads((OUT / "TSET.json").read_text())
grid, tsweep, noises = d["grid"], d["tsweep"], d["noises"]
OK = ["#0072B2", "#E69F00", "#009E73", "#D55E00"]
plt.rcParams.update({"font.family": "serif", "font.size": 11})


def acc(rows, **f):
    v = [r["acc"] for r in rows if all(r[k] == val for k, val in f.items())]
    return v[0] if v else np.nan


fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3))

# Panel A: T x noise curves
for i, T in enumerate(d["T_grid"]):
    ys = [acc(tsweep, T=T, eta=e) for e in noises]
    ax1.plot(noises, ys, "-o", color=OK[i % 4], ms=5, lw=1.8, label=f"T = {T}")
ax1.set_xlabel("label-noise rate η (train)")
ax1.set_ylabel("clean-test accuracy")
ax1.set_title("A. Vote margin T is the dominant noise-robustness lever", fontsize=10.5)
ax1.legend(title="clauses=400, s=5", fontsize=9)
ax1.spines[["top", "right"]].set_visible(False)
ax1.set_ylim(0.6, 0.97)

# Panel B: clauses x s drop heatmap
cl_grid, s_grid = d["clauses_grid"], d["s_grid"]
M = np.array([[acc(grid, eta=0.0, clauses=cl, s=s) - acc(grid, eta=0.4, clauses=cl, s=s)
               for s in s_grid] for cl in cl_grid])
im = ax2.imshow(M, cmap="RdYlGn_r", aspect="auto", vmin=-0.05, vmax=0.33)
ax2.set_xticks(range(len(s_grid))); ax2.set_xticklabels([f"{s:.0f}" for s in s_grid])
ax2.set_yticks(range(len(cl_grid))); ax2.set_yticklabels(cl_grid)
ax2.set_xlabel("specificity s"); ax2.set_ylabel("clauses")
ax2.set_title("B. Noise sensitivity (drop η0→0.4): more clauses = worse", fontsize=10.5)
for i in range(len(cl_grid)):
    for j in range(len(s_grid)):
        ax2.text(j, i, f"{M[i,j]:.2f}", ha="center", va="center", fontsize=9,
                 color="black")
fig.colorbar(im, ax=ax2, label="accuracy drop (lower = more robust)", fraction=0.046)

fig.tight_layout()
fig.savefig(OUT / "fig_tsetlin_noise.png", dpi=150, bbox_inches="tight")
print("wrote", OUT / "fig_tsetlin_noise.png")
