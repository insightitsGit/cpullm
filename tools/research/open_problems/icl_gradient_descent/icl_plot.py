#!/usr/bin/env python3
"""Figure for Discovery #9 — is in-context learning literally gradient descent?"""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

OUT = "/home/user/cpullm/output/open_problems/icl_gradient_descent"
S = json.load(open(os.path.join(OUT, "ICL.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16.5, 5.0))
fig.suptitle("Discovery #9: \"ICL = gradient descent\" vs \"ICL = ridge/Bayes\" is under-identified \u2014 "
             "the per-eigendirection fingerprint separates them", fontsize=12.0, y=1.02)

# ---- Panel A: loss curves coincide (under-identified) ----
c = S["loss_curves"]; n = np.array(c["n"], float)
axA.plot(n, c["gd"], "-o", color=BLUE, lw=2, ms=5, label="T-step GD")
axA.plot(n, c["pgd"], "-^", color=PURP, lw=2, ms=5, label="preconditioned GD")
axA.plot(n, c["ridge"], "-s", color=VERM, lw=2, ms=5, label="ridge / Bayes")
axA.plot(n, c["ols"], "-d", color=GREEN, lw=2, ms=5, label="OLS")
axA.axhline(c["bayes_floor"], color=GREY, ls=":", lw=1.2, label="Bayes floor")
axA.set_xscale("log"); axA.set_yscale("log")
axA.set_xlabel("in-context examples  n"); axA.set_ylabel("test MSE")
axA.set_title("A. Isotropic covariates: tuned mechanisms'\nloss curves coincide \u2014 no leverage to tell them apart", fontsize=11)
axA.xaxis.set_minor_locator(plt.NullLocator())
axA.legend(frameon=False, fontsize=8.3, loc="upper right")

# ---- Panel B: the separating fingerprint ----
fp = S["fingerprint"]; lam = np.array(fp["lambda"]); o = np.argsort(lam); ls = lam[o]
def srt(k): return np.array(fp[k])[o]
axB.axhline(1.0, color=GREY, ls=":", lw=0.8)
axB.plot(ls, srt("gd"),   "o", color=BLUE, ms=5, label="T-step GD (measured)")
axB.plot(ls, srt("gd_cf"), "-", color=BLUE, lw=1.3)
axB.plot(ls, srt("ridge"), "s", color=VERM, ms=5, label="ridge / Bayes")
axB.plot(ls, srt("ridge_cf"), "-", color=VERM, lw=1.3)
axB.plot(ls, srt("pgd"),  "^", color=PURP, ms=5, label="preconditioned GD")
axB.plot(ls, srt("pgd_cf"), "-", color=PURP, lw=1.1)
axB.plot(ls, srt("ols"),  "d", color=GREEN, ms=5, label="OLS")
axB.set_xscale("log")
axB.set_xlabel("covariate eigenvalue  $\\lambda_i$")
axB.set_ylabel("recovered-weight ratio  $\\hat{w}_i/w_i$")
axB.set_title("B. Anisotropic covariates ($\\kappa$=50): each mechanism\nleaves a distinct fingerprint (points=sim, lines=closed form)", fontsize=11)
axB.xaxis.set_minor_locator(plt.NullLocator())
axB.legend(frameon=False, fontsize=8.0, loc="lower right"); axB.set_ylim(-0.05, 1.15)

# ---- Panel C: distinguishability vs condition number + T-recovery inset ----
dd = S["distinguishability"]; kap = np.array(dd["kappa"], float)
axC.plot(kap, dd["residual"], "-o", color=BLUE, lw=2.3, ms=5)
axC.set_xscale("log")
axC.set_xlabel("covariate condition number  $\\kappa$")
axC.set_ylabel("GD-vs-best-ridge residual")
axC.set_title("C. Mechanisms are indistinguishable when\nwell-conditioned, separable when anisotropic", fontsize=11)
axC.xaxis.set_minor_locator(plt.NullLocator())
axC.annotate("$\\kappa$=1: any ridge\nmatches GD (resid \u2248 0)", xy=(1, 0.001), xytext=(1.3, 0.055),
             fontsize=8.2, color=GREY, arrowprops=dict(arrowstyle="->", color=GREY, lw=1))

sr = S["step_recovery"]; Tt = np.array(sr["T_true"], float); Th = np.array(sr["T_hat"], float)
axins = inset_axes(axC, width="42%", height="42%", loc="center right", borderpad=1.4)
axins.plot([Tt.min(), Tt.max()], [Tt.min(), Tt.max()], ":", color=GREY, lw=1)
axins.plot(Tt, Th, "o", color=VERM, ms=4)
axins.set_xlabel("true GD steps T", fontsize=7.5); axins.set_ylabel("recovered $\\hat{T}$", fontsize=7.5)
axins.set_title("effective step count\nis measurable", fontsize=7.8)
axins.tick_params(labelsize=7)

fig.tight_layout(rect=[0,0,1,0.98])
fig.savefig(os.path.join(OUT,"fig_icl.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT,"fig_icl.png"))
