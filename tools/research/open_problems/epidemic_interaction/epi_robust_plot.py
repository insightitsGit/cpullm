"""Robustness figure: (A) forest plot of excess synergy per condition with bootstrap CIs;
(B) threshold-shift decomposition (awareness does not move beta_c, rewiring does)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "epidemic_interaction"
A = json.load(open(OUT / "EPI_ROBUST_ANALYSIS.json"))["conditions"]
T = json.load(open(OUT / "EPI_THRESHOLD.json"))
BLUE, VERM, GREEN, ORANGE, GREY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999"

# order + classification
order = [
    ("ER_SIS_N1500", "ER · SIS · N=1500", "clean"),
    ("ER_SIS_N3000", "ER · SIS · N=3000", "clean"),
    ("BA_SIS_matched", "BA · SIS · matched w", "clean"),
    ("BA_SIS_N1500", "BA · SIS · strong w", "censored"),
    ("ER_SIR_N1500", "ER · SIR", "confound"),
    ("BA_SIR_N1500", "BA · SIR", "confound"),
]
labels, means, los, his, cols = [], [], [], [], []
for key, lab, cls in order:
    v = A[key]
    labels.append(lab); means.append(v["excess_synergy"])
    los.append(v["excess_ci"][0]); his.append(v["excess_ci"][1])
    cols.append(GREEN if cls == "clean" else (ORANGE if cls == "censored" else GREY))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.35, 1]})

y = np.arange(len(labels))[::-1]
for yi, m, lo, hi, c in zip(y, means, los, his, cols):
    ax1.plot([lo, hi], [yi, yi], color=c, lw=2.6, solid_capstyle="round")
    ax1.plot(m, yi, "o", color=c, ms=8)
ax1.axvline(0, color="#444", lw=1.2, ls="--")
ax1.set_yticks(y); ax1.set_yticklabels(labels, fontsize=10)
ax1.set_xlabel("excess synergy  =  reduction(both) − [reduction(aware)+reduction(rewire)]")
ax1.set_title("A. Super-additive synergy on epidemic burden\n(>0 = compound; green = cleanly testable)")
ax1.text(0.02, 0.02, "right of dashed line = synergy", transform=ax1.transAxes,
         fontsize=8.5, color="#444")
# legend
from matplotlib.lines import Line2D
leg = [Line2D([0], [0], color=GREEN, lw=3, label="clean test → synergy"),
       Line2D([0], [0], color=ORANGE, lw=3, label="censored (rewiring floors epidemic)"),
       Line2D([0], [0], color=GREY, lw=3, label="confounded (awareness underpowered, SIR)")]
ax1.legend(handles=leg, loc="upper right", frameon=False, fontsize=8)
ax1.grid(axis="x", alpha=0.25)

# Panel B: threshold decomposition
names = ["none", "awareness", "rewiring", "both"]
bc = [T[n]["beta_c"] for n in names]
base_bc = bc[0]
shifts = [0.0] + [bc[i] - base_bc for i in range(1, 4)]
xb = np.arange(4)
barcols = [GREY, GREEN, BLUE, VERM]
ax2.bar(xb, bc, color=barcols, width=0.62)
ax2.axhline(base_bc, color=GREY, ls="--", lw=1)
ax2.set_xticks(xb); ax2.set_xticklabels(names, fontsize=10)
ax2.set_ylabel(r"critical transmission rate  $\beta_c$")
ax2.set_title("B. Threshold test: awareness does NOT move\n"
              r"$\beta_c$; rewiring does → synergy is a size effect")
for i, (b, s) in enumerate(zip(bc, shifts)):
    txt = f"{b:.4f}" + (f"\nΔ{s:+.4f}" if i > 0 else "\n(baseline)")
    ax2.text(i, b + 0.0006, txt, ha="center", fontsize=8.5)
ax2.set_ylim(0, max(bc) * 1.22)

fig.suptitle("Discovery #2 robustness — awareness × rewiring synergy across topology, dynamics, size, and scale",
             fontsize=12.5, y=1.03)
fig.tight_layout()
figp = OUT / "fig_epi_robust.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
