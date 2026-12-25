#!/usr/bin/env python3
"""Real-LLM figure for Discovery #9: gpt-4o-mini's in-context-regression fingerprint."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/icl_gradient_descent"
S = json.load(open(os.path.join(OUT, "ICL_LLM.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB) = plt.subplots(1, 2, figsize=(12.0, 5.0))
mdl = S["model"]
fig.suptitle(f"Discovery #9 on a real model ({mdl}): in-context learning is a REGULARIZED estimator, not OLS",
             fontsize=12.0, y=1.01)

# ---- Panel A: regression scatter ----
t = np.array(S["scatter"]["true"]); p = np.array(S["scatter"]["pred"])
lim = np.nanmax(np.abs(np.concatenate([t, p]))) * 1.05
axA.plot([-lim, lim], [-lim, lim], ":", color=GREY, lw=1.2, label="y = x (perfect)")
axA.scatter(t, p, s=16, color=BLUE, alpha=0.5, edgecolor="none")
axA.set_xlabel("true  y = w\u00b7x"); axA.set_ylabel("model's predicted  y")
axA.set_title(f"A. The model really does in-context regression\n(correlation r = {S['regression_corr']:.2f}, "
              f"{S['n_valid_draws']} draws)", fontsize=11)
axA.set_xlim(-lim, lim); axA.set_ylim(-lim, lim); axA.set_aspect("equal")
axA.legend(frameon=False, fontsize=9, loc="upper left")

# ---- Panel B: fingerprint ----
lam = np.array(S["lambda"]); fp = S["fingerprint"]
o = np.argsort(lam); ls = lam[o]
llm = np.array(fp["llm_mean"])[o]; se = np.array(fp["llm_se"])[o]
axB.axhline(1.0, color=GREY, ls=":", lw=0.8)
axB.plot(ls, np.array(fp["ols_mean"])[o], "-d", color=GREEN, lw=2, ms=7, label="OLS reference (no shrink)")
axB.plot(ls, np.array(fp["ridge_mean"])[o], "-s", color=VERM, lw=2, ms=7, label="ridge reference (shrinkage)")
axB.errorbar(ls, llm, yerr=se, fmt="o", color=BLUE, ms=9, lw=2, capsize=4, label=f"{mdl} (measured)")
axB.set_xscale("log")
axB.set_xlabel("covariate eigenvalue  $\\lambda_i$  (variance of direction i)")
axB.set_ylabel("recovered-weight ratio  $\\hat w_i / w_i$")
axB.set_title("B. The model's fingerprint tracks RIDGE, not OLS:\nit under-recovers low-variance directions", fontsize=11)
axB.xaxis.set_minor_locator(plt.NullLocator())
axB.annotate(f"closer to ridge:\n||LLM\u2212ridge||={S['dist_to_ridge']:.2f}  vs\n||LLM\u2212OLS||={S['dist_to_ols']:.2f}",
             xy=(ls[0], llm[0]), xytext=(0.30, 0.62), textcoords="axes fraction",
             fontsize=8.6, color="#333", bbox=dict(boxstyle="round", fc="#f6f7f9", ec="#ccc"))
axB.legend(frameon=False, fontsize=8.6, loc="lower right")

fig.tight_layout(rect=[0,0,1,0.97])
fig.savefig(os.path.join(OUT, "fig_icl_llm.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_icl_llm.png"))
