#!/usr/bin/env python3
"""Hardening figure for Discovery #7."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/llm_reasoning"
H = json.load(open(os.path.join(OUT, "HARDEN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16.5, 5.0))
fig.suptitle("Hardening Discovery #7: the reasoning-collapse diagnostic survives finite-sample measurement and "
             "functional-form changes \u2014 and has a clean validity bound", fontsize=12.5, y=1.02)

# ---- Panel A: H1 finite-sample ---------------------------------------------
h1 = H["H1"]; m = np.array(h1["m_inst"], float)
axA.fill_between(m, h1["EL_ex_lo"], h1["EL_ex_hi"], color=BLUE, alpha=0.18)
axA.plot(m, h1["EL_ex_mean"], "-o", color=BLUE, lw=2.2, ms=4, label="budget-limited reasoner (w=1)")
axA.fill_between(m, h1["EL_pm_lo"], h1["EL_pm_hi"], color=GREY, alpha=0.22)
axA.plot(m, h1["EL_pm_mean"], "-o", color=GREY, lw=2.2, ms=4, label="pattern-matcher (w=0)")
axA.axhline(0.5, color="k", ls=":", lw=0.8, alpha=0.5)
axA.set_xscale("log")
axA.set_xticks(m); axA.set_xticklabels([int(x) for x in m])
axA.xaxis.set_minor_locator(plt.NullLocator())
axA.set_xlabel("problems measured per complexity level")
axA.set_ylabel("estimated budget-elasticity  \u00ca_L")
sep = h1["min_minst_separates"]
axA.set_title("A. Finite-sample: the two camps separate on the\nbudget axis from ~%d problems/level"%sep, fontsize=11)
axA.text(0.52, 0.03, "recovered executor weight (true w=0.5):\n"
         + "  ".join("%d:%.2f"%(int(mm),ww) for mm,ww in zip(h1["m_inst"], h1["what_mean"])),
         transform=axA.transAxes, fontsize=8.0, color="#333",
         bbox=dict(boxstyle="round", fc="#f6f7f9", ec="#ccc"))
axA.legend(frameon=False, fontsize=9, loc="center right")
axA.set_ylim(-0.1, 1.15)

# ---- Panel B: H2 functional-form robustness --------------------------------
h2 = H["H2"]
styles = {
    "baseline (hard budget, logistic PM)": (BLUE,  "o", "-"),
    "soft budget (answer compression)":    (VERM,  "s", "--"),
    "power-law PM coverage":               (GREEN, "^", "-."),
    "stretched-exp difficulty":            (PURP,  "D", ":"),
}
for name, v in h2["variants"].items():
    c, mk, ls = styles[name]
    axB.plot(v["elasticity"], v["pert_sens"], ls, color=c, marker=mk, ms=5, lw=1.6, label=name)
axB.scatter([0,1],[0.84,0.0], s=10, color="k", zorder=5)
axB.annotate("pattern-matching\ncorner", xy=(0.0,0.83), xytext=(0.12,0.62), fontsize=8.5, color=GREY,
             arrowprops=dict(arrowstyle="->", color=GREY, lw=1.0))
axB.annotate("budget-limited\nreasoning corner", xy=(0.95,0.0), xytext=(0.42,0.18), fontsize=8.5, color=BLUE,
             arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.0))
axB.set_xlabel("budget-elasticity  E_L")
axB.set_ylabel("perturbation-sensitivity  S_\u03b4")
axB.set_title("B. The orthogonal-axes structure is\nform-independent (4 model variants)", fontsize=11)
axB.legend(frameon=False, fontsize=7.6, loc="upper right")
axB.set_xlim(-0.08, 1.08); axB.set_ylim(-0.05, 0.95)

# ---- Panel C: H3 identifiability bound -------------------------------------
h3 = H["H3"]; ratio = np.array(h3["ratio_H_over_L"]); rescue = np.array(h3["rescue_w1"]); el = np.array(h3["EL_w1"])
order = np.argsort(ratio)
ratio, rescue, el = ratio[order], rescue[order], el[order]
axC.axvspan(1.0, ratio.max()*1.1, color=GREEN, alpha=0.08)
axC.axvspan(ratio.min()*0.9, 1.0, color=VERM, alpha=0.08)
axC.plot(ratio, rescue, "-o", color=ORANGE, lw=2.3, ms=5, label="budget-rescue fraction (w=1)")
axC.plot(ratio, el, "-s", color=BLUE, lw=1.8, ms=4, label="budget-elasticity E_L (w=1)")
axC.axvline(1.0, color="k", ls="--", lw=1.0)
axC.set_xscale("log")
axC.set_xlabel("error-horizon / output budget   (H / L)")
axC.set_ylabel("diagnostic value for a genuine reasoner")
axC.set_title("C. The budget axis identifies reasoning\nONLY where tokens bind (H/L > 1)", fontsize=11)
axC.text(0.63, 0.92, "tokens bind\n(faithful)", transform=axC.transAxes, fontsize=9, color=GREEN, ha="center")
axC.text(0.22, 0.60, "error-compounding\nmasks reasoning", transform=axC.transAxes, fontsize=9, color=VERM, ha="center")
axC.legend(frameon=False, fontsize=8.3, loc="center left")
axC.set_ylim(-0.05, 1.05)

fig.tight_layout(rect=[0,0,1,0.98])
fig.savefig(os.path.join(OUT,"fig_reason_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT,"fig_reason_harden.png"))
