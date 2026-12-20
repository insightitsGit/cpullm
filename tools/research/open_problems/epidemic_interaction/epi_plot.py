"""Figure: (1) I_stat surface heatmap over awareness x rewiring; (2) additive-prediction
vs observed prevalence reduction at the strong corner (the synergy gap). Okabe-Ito."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "epidemic_interaction"
d = json.load(open(OUT / "EPI.json"))
a = json.load(open(OUT / "EPI_ANALYSIS.json"))
res = d["results"]
ALPHAS = d["meta"]["alphas"]; WS = d["meta"]["ws"]
BLUE, VERM, GREEN, ORANGE = "#0072B2", "#D55E00", "#009E73", "#E69F00"


def cell(al, w):
    return np.mean([r["istat"] for r in res if r["alpha"] == al and r["w"] == w])

M = np.array([[cell(al, w) for w in WS] for al in ALPHAS])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.5))

# Panel 1: heatmap
im = ax1.imshow(M, origin="lower", cmap="magma_r", aspect="auto")
ax1.set_xticks(range(len(WS))); ax1.set_xticklabels(WS)
ax1.set_yticks(range(len(ALPHAS))); ax1.set_yticklabels(ALPHAS)
ax1.set_xlabel("rewiring rate  w  (adaptive distancing)")
ax1.set_ylabel("awareness  α  (transmission reduction)")
ax1.set_title("Stationary prevalence I_stat\n(darker = fewer infected)")
for i in range(len(ALPHAS)):
    for j in range(len(WS)):
        ax1.text(j, i, f"{M[i,j]:.3f}", ha="center", va="center",
                 color="white" if M[i, j] > 0.33 else "black", fontsize=9)
fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04, label="I_stat")

# Panel 2: synergy bar at strong corner
sc = a["strong_corner"]
red_aw = sc["reduction_awareness_only"]
red_rw = sc["reduction_rewiring_only"]
red_both = sc["reduction_both"]
add_pred = red_aw + red_rw
labels = ["awareness\nonly", "rewiring\nonly", "additive\nprediction", "BOTH\n(observed)"]
vals = [red_aw, red_rw, add_pred, red_both]
cols = [GREEN, BLUE, "#999999", VERM]
x = np.arange(4)
bars = ax2.bar(x, vals, color=cols, width=0.62)
ax2.set_xticks(x); ax2.set_xticklabels(labels, fontsize=9)
ax2.set_ylabel("reduction in prevalence vs no intervention")
ax2.set_title(f"Layered protections COMPOUND (synergy)\nα={sc['alpha']}, w={sc['w']}")
for b, v in zip(bars, vals):
    ax2.text(b.get_x() + b.get_width() / 2, v + 0.006, f"{v:.3f}", ha="center", fontsize=9)
# synergy gap annotation
ax2.annotate("", xy=(3, red_both), xytext=(3, add_pred),
             arrowprops=dict(arrowstyle="<->", color=VERM, lw=1.6))
ax2.text(3.32, (red_both + add_pred) / 2,
         f"synergy\n+{sc['excess_synergy']:.3f}\nCI[{sc['excess_ci'][0]:.3f},{sc['excess_ci'][1]:.3f}]",
         color=VERM, fontsize=8.5, va="center")
ax2.axhline(add_pred, color="#999999", ls="--", lw=1)
ax2.set_ylim(0, red_both * 1.25)

fig.suptitle("Discovery #2 — do two behavioral protections compound or saturate? "
             "(adaptive-SIS, N=1500, 10 seeds)", fontsize=12, y=1.02)
fig.tight_layout()
figp = OUT / "fig_epi_interaction.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
