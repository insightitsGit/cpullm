#!/usr/bin/env python3
"""Discovery #11 figure: BatchNorm -- ICS is a bystander; gradient conditioning carries the benefit."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/batchnorm_ics"
S = json.load(open(os.path.join(OUT, "BN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #11: how does BatchNorm help? Internal covariate shift is a bystander; gradient conditioning carries the benefit",
             fontsize=11.8, y=1.02)

pb = S["corr"]["plain_vs_BN"]; sweep = S["sweep"]; c = S["corr"]

# ---- Panel A: BN does not reduce ICS, yet trains far faster ----
labels = ["ICS\n(Santurkar def)", "steps to\nthreshold", "max stable\nlearning rate"]
plain = [pb["ICS_plain"], pb["speed_plain"], max(pb["maxlr_plain"], 0.004)]
bn    = [pb["ICS_BN"],    pb["speed_BN"],    pb["maxlr_BN"]]
x = np.arange(3); w = 0.36
# normalize each metric to the plain value so they share an axis; annotate raw
norm_plain = [1.0, 1.0, 1.0]
norm_bn = [bn[i]/plain[i] for i in range(3)]
axA.bar(x - w/2, norm_plain, w, color=GREY, label="plain", edgecolor="white")
axA.bar(x + w/2, norm_bn, w, color=BLUE, label="BN", edgecolor="white")
axA.axhline(1.0, color="#333", lw=0.6)
axA.set_yscale("log")
axA.set_xticks(x); axA.set_xticklabels(labels, fontsize=9)
axA.set_ylabel("value relative to plain (log)")
axA.set_title("A. BN does NOT reduce ICS (0.11 vs 0.10)\nyet trains ~9\u00d7 faster at \u2265100\u00d7 the LR", fontsize=10.5)
raw = [f"{pb['ICS_plain']:.2f}\u2192{pb['ICS_BN']:.2f}", f"{pb['speed_plain']:.0f}\u2192{pb['speed_BN']:.0f}",
       f"{pb['maxlr_plain']:.2f}\u2192{pb['maxlr_BN']:.2f}"]
for i, t in enumerate(raw):
    axA.text(i, min(max(norm_bn[i], 1.0)*1.35, 24), t, ha="center", fontsize=8.0, color="#333")
axA.legend(frameon=False, fontsize=9, loc="upper left")
axA.set_ylim(0.004, 40)

# ---- Panel B: noisy-BN sweep -- tripling ICS is free until the landscape also breaks ----
ics = np.array([t["ICS"] for t in sweep]); spd = np.array([t["speed"] for t in sweep]); lv = np.array([t["loss_var"] for t in sweep])
axB.plot(ics, spd, "-o", color=BLUE, lw=2, ms=7, label="steps to threshold")
axB.axvspan(ics.min(), 0.33, color=GREEN, alpha=0.08)
axB.annotate("tripling ICS here\ncosts ~nothing", xy=(0.2, spd[0]), xytext=(0.12, spd[0]+120),
             fontsize=8.4, color="#2a7", ha="center")
axB.set_xscale("log")
axB.set_xlabel("internal covariate shift (injected, log)"); axB.set_ylabel("steps to loss threshold (lower=faster)")
axB.set_title("B. Hold BN fixed, inject ICS: speed is flat while\nICS triples; it falls only when noise destroys smoothness", fontsize=10.3)
axB.xaxis.set_minor_locator(plt.NullLocator())
ax2 = axB.twinx(); ax2.plot(ics, lv, "--s", color=VERM, lw=1.4, ms=5, alpha=0.8)
ax2.set_ylabel("loss-landscape roughness", color=VERM); ax2.tick_params(axis="y", colors=VERM)
ax2.set_yscale("log"); ax2.spines["top"].set_visible(False)
axB.legend(frameon=False, fontsize=8.4, loc="upper left")

# ---- Panel C: which variable predicts optimization speed? ----
names = ["ICS", "loss\nsmoothness", "max stable\nLR (conditioning)"]
vals = [abs(c["speed_ICS"]), abs(c["speed_lossvar"]), abs(c["speed_maxlr"])]
cols = [GREY, ORANGE, BLUE]
axC.bar(names, vals, color=cols, edgecolor="white", width=0.62)
for i, v in enumerate(vals): axC.text(i, v+0.02, f"{v:.2f}", ha="center", fontsize=9)
axC.set_ylabel("|correlation| with optimization speed")
axC.set_ylim(0, 1.0)
axC.set_title("C. Across all runs, gradient conditioning predicts\nspeed; ICS and raw smoothness barely do", fontsize=10.3)

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_bn.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_bn.png"))
