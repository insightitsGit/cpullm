#!/usr/bin/env python3
"""Hardening figure for Discovery #9."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/icl_gradient_descent"
H = json.load(open(os.path.join(OUT, "HARDEN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16.5, 5.0))
fig.suptitle("Discovery #9 — hardening: the fingerprint diagnostic is usable from finite noisy data, "
             "recovers mixtures, and survives distribution shift", fontsize=11.6, y=1.02)

# ---- H1: finite-sample classification ----
h1 = H["H1"]; m = np.array(h1["m"], float)
axA.plot(m, h1["nondegenerate"], "-o", color=GREEN, lw=2.3, ms=6, label="GD / precond-GD / ridge")
axA.plot(m, h1["by_mech"]["ols"], "-s", color=GREY, lw=2, ms=5, label="OLS (converged-limit horizon)")
axA.plot(m, h1["overall"], ":", color=BLUE, lw=1.6, label="overall (4-way)")
axA.axhline(1.0, color=GREY, ls=":", lw=0.7)
axA.set_xscale("log"); axA.set_ylim(0, 1.08)
axA.set_xlabel("probe contexts per direction  m"); axA.set_ylabel("mechanism-classification accuracy")
axA.set_title("H1. Identify the mechanism from a noisy\nfinite fingerprint \u2014 100% for distinct mechanisms", fontsize=11)
axA.xaxis.set_minor_locator(plt.NullLocator())
axA.legend(frameon=False, fontsize=8.3, loc="center right")

# ---- H2: mixture recovery ----
h2 = H["H2"]; al = np.array(h2["alpha"], float)
axB.plot([0,1],[0,1], ":", color=GREY, lw=1.2, label="ideal")
axB.fill_between(al, h2["alpha_hat_lo"], h2["alpha_hat_hi"], color=PURP, alpha=0.2)
axB.plot(al, h2["alpha_hat_mean"], "-o", color=PURP, lw=2.3, ms=6, label="recovered  $\\hat\\alpha$")
axB.set_xlabel("true mixture  $\\alpha$   (learner = $\\alpha$\u00b7GD + (1\u2212$\\alpha$)\u00b7ridge)")
axB.set_ylabel("recovered mixture  $\\hat\\alpha$")
axB.set_title("H2. A GD/ridge blend is decomposed:\nthe mixture fraction is recovered", fontsize=11)
axB.legend(frameon=False, fontsize=9, loc="upper left")

# ---- H3: distributional robustness ----
h3 = H["H3"]["identifiability"]
order = [("isotropic_ctrl","isotropic\n(control)",GREY),
         ("gauss_geom","Gaussian\ngeometric",BLUE),
         ("student_t","Student-t\n(heavy tail)",VERM),
         ("power_law","power-law\nspectrum",ORANGE),
         ("momentum_gd","momentum\nGD",GREEN)]
xs = np.arange(len(order)); vals=[h3[k] for k,_,_ in order]; cols=[c for _,_,c in order]
axC.bar(xs, vals, color=cols, width=0.68)
for i,v in enumerate(vals): axC.text(i, v+0.004, f"{v:.3f}", ha="center", fontsize=8.5)
axC.axhline(h3["isotropic_ctrl"], color=GREY, ls=":", lw=1, label="indistinguishable level")
axC.set_xticks(xs); axC.set_xticklabels([l for _,l,_ in order], fontsize=8.3)
axC.set_ylabel("GD identifiability (best-ridge-fit residual)")
axC.set_title("H3. GD stays distinguishable from ridge under\nheavy tails, power-law spectra, momentum", fontsize=11)
axC.text(0.5, 0.97, "momentum-GD still classifies as GD-family", transform=axC.transAxes,
         ha="center", va="top", fontsize=8.2, color="#333",
         bbox=dict(boxstyle="round", fc="#f6f7f9", ec="#ccc"))
axC.legend(frameon=False, fontsize=8.2, loc="center right")

fig.tight_layout(rect=[0,0,1,0.98])
fig.savefig(os.path.join(OUT,"fig_icl_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT,"fig_icl_harden.png"))
