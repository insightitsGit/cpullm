#!/usr/bin/env python3
"""Discovery #10 figure: the sharpness->generalization link is carried by a gauge coordinate."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/flat_minima_generalization"
S = json.load(open(os.path.join(OUT, "FLAT.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #10: flat minima and generalization — the sharpness\u2192generalization link lives on the balanced manifold",
             fontsize=12.5, y=1.02)

tr = S["trained"]; at = S["attack"]; sw = S["sweep"]
gap = np.array(tr["gap"])

def fitline(ax, x, y, color):
    x = np.array(x); y = np.array(y)
    b, a = np.polyfit(x, y, 1)
    xs = np.linspace(x.min(), x.max(), 50)
    ax.plot(xs, a + b*xs, "-", color=color, lw=1.6, alpha=0.9)

# ---- Panel A: trained ensemble (near-balanced) ----
raw = np.array(tr["S_raw"])
axA.scatter(raw, gap, s=34, color=BLUE, alpha=0.8, edgecolor="none")
fitline(axA, raw, gap, BLUE)
axA.set_xlabel("raw sharpness  $S_{\\mathrm{raw}}$"); axA.set_ylabel("generalization error (test loss)")
axA.set_title(f"A. Trained models (near-balanced):\nflatness DOES predict generalization  (r = {tr['corr_raw']:+.2f})", fontsize=11)
axA.annotate(f"mean imbalance \u2248 {np.mean(tr['imbalance']):.2f}\n(optimizers sit here)",
             xy=(0.96,0.05), xycoords="axes fraction", ha="right", va="bottom",
             fontsize=8.6, color="#333", bbox=dict(boxstyle="round", fc="#eef5fb", ec="#ccd"))

# ---- Panel B: Dinh attack -- raw vs adaptive, trained vs attacked ----
labels = ["raw\nsharpness", "adaptive\n(scale-inv.)"]
xpos = np.arange(2); w = 0.36
trained_c = [tr["corr_raw"], tr["corr_adapt"]]
attack_c  = [at["corr_raw"], at["corr_adapt"]]
axB.bar(xpos - w/2, trained_c, w, color=[BLUE, GREEN], label="trained (balanced)", edgecolor="white")
axB.bar(xpos + w/2, attack_c,  w, color=[BLUE, GREEN], alpha=0.45, hatch="//",
        label="after Dinh rescaling attack", edgecolor="white")
axB.axhline(0, color="#333", lw=0.8)
axB.set_xticks(xpos); axB.set_xticklabels(labels)
axB.set_ylabel("correlation with generalization error")
axB.set_ylim(-0.05, 0.8)
axB.set_title("B. Dinh attack (function & generalization UNCHANGED):\nraw sharpness decouples; adaptive is immune", fontsize=11)
axB.legend(frameon=False, fontsize=8.4, loc="upper right")
for i,(t,a) in enumerate(zip(trained_c, attack_c)):
    axB.text(i - w/2, t+0.02, f"{t:+.2f}", ha="center", fontsize=8.3)
    axB.text(i + w/2, a+0.02, f"{a:+.2f}", ha="center", fontsize=8.3)

# ---- Panel C: sweep correlation vs injected imbalance ----
imb = np.array([s["mean_imbalance"] for s in sw])
cr  = np.array([s["corr_raw"] for s in sw]);   crsd = np.array([s["corr_raw_sd"] for s in sw])
ca  = np.array([s["corr_adapt"] for s in sw]); casd = np.array([s["corr_adapt_sd"] for s in sw])
o = np.argsort(imb)
axC.fill_between(imb[o], (cr-crsd)[o], (cr+crsd)[o], color=BLUE, alpha=0.15)
axC.fill_between(imb[o], (ca-casd)[o], (ca+casd)[o], color=GREEN, alpha=0.15)
axC.plot(imb[o], cr[o], "-o", color=BLUE, lw=2, ms=6, label="raw sharpness")
axC.plot(imb[o], ca[o], "-s", color=GREEN, lw=2, ms=6, label="adaptive (scale-inv.)")
axC.set_xscale("log")
axC.axvline(np.mean(tr["imbalance"]), color=GREY, ls=":", lw=1.2)
axC.annotate("trained\nmodels", xy=(np.mean(tr["imbalance"]), 0.08), fontsize=8.4, color="#555", ha="center")
axC.set_xlabel("injected imbalance  (gauge coordinate, log scale)")
axC.set_ylabel("correlation with generalization error")
axC.set_title("C. Raw sharpness decays with imbalance;\nadaptive sharpness is flat (gauge-invariant)", fontsize=11)
axC.set_ylim(0, 0.72); axC.xaxis.set_minor_locator(plt.NullLocator())
axC.legend(frameon=False, fontsize=9, loc="center right")

fig.tight_layout(rect=[0,0,1,0.96])
fig.savefig(os.path.join(OUT, "fig_flat.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_flat.png"))
