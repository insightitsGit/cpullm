#!/usr/bin/env python3
"""Discovery #11 hardening figure."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/batchnorm_ics"
S = json.load(open(os.path.join(OUT, "HARDEN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #11 hardening: BN's speed/large-LR benefit is robust across architectures; it tracks gradient conditioning, not ICS",
             fontsize=11.0, y=1.02)

# H1
h1 = S["H1"]; configs = [h["config"] for h in h1 if h["norm"] == "none"]
plain = [next(h["speed"] for h in h1 if h["config"] == c and h["norm"] == "none") for c in configs]
bn = [next(h["speed"] for h in h1 if h["config"] == c and h["norm"] == "batch") for c in configs]
x = np.arange(len(configs)); w = 0.38
axA.bar(x - w/2, plain, w, color=GREY, label="plain", edgecolor="white")
axA.bar(x + w/2, bn, w, color=BLUE, label="BatchNorm", edgecolor="white")
axA.set_yscale("log"); axA.set_xticks(x); axA.set_xticklabels(configs, fontsize=8, rotation=12)
axA.set_ylabel("steps to threshold (log, lower=faster)")
axA.set_title("H1. BN faster in every architecture\n(depths 5/9, width 128, tanh)", fontsize=10.2)
axA.legend(frameon=False, fontsize=9, loc="upper right")

# H2
h2 = S["H2"]; norms = [h["norm"] for h in h2]
sp = [h["speed"] for h in h2]; ml = [h["max_lr"] for h in h2]
cols = {"none": GREY, "batch": BLUE, "layer": ORANGE}
axB.bar(range(3), sp, color=[cols[n] for n in norms], edgecolor="white", width=0.6)
for i, (s_, m_) in enumerate(zip(sp, ml)):
    axB.text(i, s_ + 15, f"maxLR={m_:.2f}", ha="center", fontsize=8.2)
axB.set_xticks(range(3)); axB.set_xticklabels(["plain", "BatchNorm", "LayerNorm"])
axB.set_ylabel("steps to threshold (lower=faster)")
axB.set_title("H2. Alternative conditioner: LayerNorm helps only\nmildly \u2014 BN's conditioning is partly batch-specific", fontsize=10.2)

# H3
h3 = S["H3"]; gains = [h["gain"] for h in h3]; sp3 = [h["speed"] for h in h3]; ml3 = [h["max_lr"] for h in h3]
axC.plot(gains, sp3, "-o", color=VERM, lw=2, ms=7, label="steps to threshold")
axC.set_xscale("log", base=2); axC.set_xlabel("init gain (ill-conditioning knob)")
axC.set_ylabel("steps to threshold", color=VERM); axC.tick_params(axis="y", colors=VERM)
axC.set_title(f"H3. Detuning init conditioning moves speed\n(corr speed\u2013maxLR = {S['summary']['H3_corr_speed_maxlr']:+.2f})", fontsize=10.2)
c2 = axC.twinx(); c2.plot(gains, ml3, "--s", color=BLUE, lw=1.6, ms=6)
c2.set_ylabel("max stable LR", color=BLUE); c2.tick_params(axis="y", colors=BLUE); c2.spines["top"].set_visible(False)
axC.xaxis.set_minor_locator(plt.NullLocator())
axC.legend(frameon=False, fontsize=8.4, loc="upper center")

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_bn_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_bn_harden.png"))
