"""Figure for Discovery #4: regional stability is a sqrt(M) portfolio, insensitive to connectivity;
dispersal stabilizes only locally; environmental correlation collapses the portfolio."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "metacommunity_stability"
D = json.load(open(OUT / "META.json"))["cells"]
BLUE, VERM, GREEN, ORANGE, GREY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999"
DS = [0.0, 0.002, 0.01, 0.05, 0.2, 0.5]
TOPOS = ["complete", "ring", "star", "random"]


def cm(tag, M, d, topo, rho, metric):
    return float(np.mean(D[f"{tag}|M={M}|d={d}|topo={topo}|rho={rho}"][metric]))


fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14, 4.4))

# Panel A: regional (flat, topology-invariant) vs local (rising) vs dispersal
xr = [d if d > 0 else 0.0008 for d in DS]  # for log axis, nudge 0
reg = np.array([[cm("A", 16, d, t, 0.0, "regional") for d in DS] for t in TOPOS])
loc = np.array([[cm("A", 16, d, t, 0.0, "local") for d in DS] for t in TOPOS])
ax1.fill_between(xr, reg.min(0), reg.max(0), color=BLUE, alpha=0.18)
ax1.plot(xr, reg.mean(0), "o-", color=BLUE, lw=2.2, label="regional (whole metacommunity)")
ax1.fill_between(xr, loc.min(0), loc.max(0), color=VERM, alpha=0.18)
ax1.plot(xr, loc.mean(0), "s-", color=VERM, lw=2.2, label="local (single patch)")
ax1.set_xscale("log")
ax1.set_xlabel("dispersal rate  d   (log scale)")
ax1.set_ylabel("invariability  (mean / SD)")
ax1.set_title("A. Dispersal stabilizes LOCALLY but not\nregionally (M=16; band = 4 topologies)")
ax1.grid(alpha=0.25); ax1.set_ylim(0, 11.5)
ax1.legend(frameon=False, fontsize=8.5, loc="center left")
ax1.annotate("regional: flat across dispersal\nAND all 4 topologies (CV 0.7%)", xy=(0.01, 10.0),
             xytext=(0.0012, 7.2), fontsize=8, color=BLUE)
ax1.annotate("local: rises with\ndispersal (+2.6)", xy=(0.5, 4.2), xytext=(0.03, 6.6),
             fontsize=8, color=VERM, arrowprops=dict(arrowstyle="->", color=VERM))

# Panel B: portfolio sqrt(M)
Ms = [2, 4, 8, 16, 32, 64]
regB = [cm("B", M, 0.05, "complete", 0.0, "regional") for M in Ms]
locB = [cm("B", M, 0.05, "complete", 0.0, "local") for M in Ms]
ax2.plot(Ms, regB, "o-", color=BLUE, lw=2.2, label="regional")
ax2.plot(Ms, locB, "s-", color=VERM, lw=2.2, label="local")
ideal = regB[0] * np.sqrt(np.array(Ms) / Ms[0])
ax2.plot(Ms, ideal, "--", color=GREY, lw=1.6, label="ideal √M portfolio")
ax2.set_xscale("log"); ax2.set_yscale("log")
ax2.set_xlabel("number of patches  M  (log)")
ax2.set_ylabel("invariability (log)")
ax2.set_title("B. Regional stability is a √M portfolio in\npatch count (slope 0.499); local is flat")
ax2.legend(frameon=False, fontsize=8.5, loc="upper left")
ax2.grid(alpha=0.25, which="both")

# Panel C: environmental correlation collapses the portfolio
for rho, col in [(0.0, GREEN), (0.5, ORANGE), (0.9, VERM)]:
    y = [cm("C", 16, d, "complete", rho, "regional") for d in DS]
    ax3.plot(xr, y, "o-", color=col, lw=2.2, label=f"ρ = {rho}")
ax3.set_xscale("log")
ax3.set_xlabel("dispersal rate  d  (log)")
ax3.set_ylabel("regional invariability")
ax3.set_title("C. The portfolio runs on asynchrony:\nenvironmental correlation ρ collapses it")
ax3.legend(frameon=False, fontsize=9, title="env. correlation")
ax3.grid(alpha=0.25); ax3.set_ylim(0, 11)

fig.suptitle("Discovery #4 — metacommunity stability is set by the number of asynchronous patches, "
             "not by how they are connected (200 seeds)", fontsize=11.5, y=1.02)
fig.tight_layout()
figp = OUT / "fig_metacommunity.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
