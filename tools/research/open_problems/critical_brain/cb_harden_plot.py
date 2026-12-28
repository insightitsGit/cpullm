#!/usr/bin/env python3
"""Discovery #14 hardening figure."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/critical_brain"
S = json.load(open(os.path.join(OUT, "CB_HARDEN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #14 hardening: the scaling battery survives subsampling and finite N, and catches a mimic with IDENTICAL marginals",
             fontsize=10.9, y=1.02)

# H1 subsampling
h1 = S["H1"]; p = [h["p"] for h in h1]; dg = [h["dgamma"] for h in h1]; sr = [h["shape_residual"] for h in h1]
axA.plot(p, dg, "-o", color=GREEN, lw=2, ms=7, label="scaling mismatch |\u0394\u03b3|/\u03b3")
axA.plot(p, sr, "--s", color=ORANGE, lw=1.8, ms=6, label="shape residual")
axA.axhline(0.4, color=VERM, ls=":", lw=1.2); axA.text(0.52, 0.42, "fail zone", color=VERM, fontsize=8)
axA.axhline(1.1, color=GREY, ls=":", lw=1.0); axA.text(0.52, 1.12, "mimic \u0394\u03b3 \u2248 1.1", color=GREY, fontsize=8)
axA.set_xlabel("fraction of events observed  p"); axA.set_ylabel("discriminator value")
axA.invert_xaxis()
axA.set_title("H1. Subsampling a critical process: the battery\ndegrades gracefully, stays out of the fail zone", fontsize=9.9)
axA.legend(frameon=False, fontsize=8.3, loc="upper left")

# H2 matched-marginal mimic
c = S["H2"]["critical"]; mm = S["H2"]["matched_mimic"]
x = np.arange(2); w = 0.36
axB.bar(x - w/2, [c["dgamma"], mm["dgamma"]], w, color=[GREEN, VERM], edgecolor="white", label="|\u0394\u03b3|/\u03b3")
axB.bar(x + w/2, [c["shape_residual"], mm["shape_residual"]], w, color=[GREEN, VERM], alpha=0.5, hatch="///", edgecolor="white", label="shape residual")
axB.axhline(0.4, color=VERM, ls=":", lw=1.2); axB.text(1.2, 0.43, "fail zone", color=VERM, fontsize=8)
axB.set_xticks(x); axB.set_xticklabels([f"critical\n\u03c4={c['tau']:.2f},\u03b1={c['alpha']:.2f}",
                                        f"matched mimic\n\u03c4={mm['tau']:.2f},\u03b1={mm['alpha']:.2f}"], fontsize=8.5)
axB.set_ylabel("discriminator value")
axB.set_title("H2. Mimic with IDENTICAL marginals (same \u03c4,\u03b1):\nscaling relation + shape still catch it", fontsize=9.9)
axB.legend(frameon=False, fontsize=8.3, loc="upper left")

# H3 finite-size
h3 = S["H3"]; n = [h["n"] for h in h3]
axC.plot(n, [h["crit_dgamma"] for h in h3], "-o", color=GREEN, lw=2, ms=7, label="critical")
axC.plot(n, [h["mimic_dgamma"] for h in h3], "-s", color=VERM, lw=2, ms=7, label="stochastic mimic")
axC.axhline(0.4, color="#333", ls=":", lw=1.0); axC.text(6000, 0.45, "fail threshold", fontsize=8, color="#333")
axC.set_xscale("log"); axC.set_xlabel("number of avalanches N"); axC.set_ylabel("scaling mismatch |\u0394\u03b3|/\u03b3")
axC.set_title("H3. Finite-size robustness: critical/mimic\nseparation persists down to N = 5000", fontsize=9.9)
axC.legend(frameon=False, fontsize=8.5, loc="center right")
axC.xaxis.set_minor_locator(plt.NullLocator())

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_cb_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_cb_harden.png"))
