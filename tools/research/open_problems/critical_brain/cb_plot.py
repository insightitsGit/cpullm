#!/usr/bin/env python3
"""Discovery #14 figure: power-law exponents don't separate criticality; the scaling relation + shape collapse do."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/critical_brain"
S = json.load(open(os.path.join(OUT, "CB.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

names = ["A_critical", "B_subcritical", "C_stochastic_mimic"]
labels = {"A_critical": "A. critical (m=1)", "B_subcritical": "B. subcritical (m=0.9)",
          "C_stochastic_mimic": "C. stochastic mimic"}
cols = {"A_critical": GREEN, "B_subcritical": BLUE, "C_stochastic_mimic": VERM}
cond = {c["name"]: c for c in S["conditions"]}

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #14: power-law avalanche exponents do NOT prove criticality \u2014 the scaling relation + shape collapse are what discriminate",
             fontsize=11.3, y=1.02)

# ---- Panel A: size distributions -- all look power-law ----
for nm in names:
    d = S["dists"][nm]
    axA.loglog(d["size_x"], d["size_y"], "o-", color=cols[nm], ms=4, lw=1.3, label=labels[nm])
axA.set_xlabel("avalanche size S"); axA.set_ylabel("P(S)")
axA.set_title("A. All three give power-law size distributions\n(exponent-fitting alone cannot tell them apart)", fontsize=10.2)
axA.legend(frameon=False, fontsize=8.2, loc="lower left")
txt = "  ".join([f"{labels[nm].split('.')[0]}: \u03c4={cond[nm]['tau']:.2f}" for nm in names])
axA.text(0.02, 0.02, txt, transform=axA.transAxes, fontsize=7.6, color="#444")

# ---- Panel B: scaling relation <S|T> vs T ----
for nm in names:
    c = S["sd_curves"][nm]
    axB.loglog(c["T"], c["meanS"], "o-", color=cols[nm], ms=5, lw=1.5,
               label=f"{labels[nm].split('.')[0]}: \u03b3={cond[nm]['gamma_measured']:.2f} (pred {cond[nm]['gamma_predicted']:.2f})")
axB.set_xlabel("avalanche duration T"); axB.set_ylabel("mean size  \u27e8S | T\u27e9")
axB.set_title("B. Scaling relation \u27e8S|T\u27e9~T^\u03b3: the mimic is FLAT\n(\u03b3\u22480) while critical rises \u2014 the discriminator", fontsize=10.2)
axB.legend(frameon=False, fontsize=8.0, loc="upper left")
axB.xaxis.set_minor_locator(plt.NullLocator()); axB.yaxis.set_minor_locator(plt.NullLocator())

# ---- Panel C: the two discriminators as bars ----
x = np.arange(3); w = 0.38
dg = [cond[nm]["dgamma"] for nm in names]
sr = [cond[nm]["shape_residual"] for nm in names]
axC.bar(x - w/2, dg, w, color=[cols[nm] for nm in names], edgecolor="white", label="scaling-relation mismatch |\u0394\u03b3|/\u03b3")
axC.bar(x + w/2, sr, w, color=[cols[nm] for nm in names], edgecolor="white", hatch="///", alpha=0.6, label="shape-collapse residual")
axC.axhline(0.25, color="#333", ls="--", lw=0.8)
axC.text(2.4, 0.27, "fail threshold", fontsize=7.6, color="#333")
axC.set_xticks(x); axC.set_xticklabels([labels[nm].split(".")[0] for nm in names])
axC.set_ylabel("discriminator value (lower = more critical-like)")
axC.set_title("C. Both discriminators flag the stochastic mimic (C)\ndespite its textbook power-law exponents", fontsize=10.2)
for i, v in enumerate(dg): axC.text(i - w/2, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
axC.legend(frameon=False, fontsize=8.0, loc="upper left")
axC.set_ylim(0, 1.25)

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_cb.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_cb.png"))
