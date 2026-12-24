#!/usr/bin/env python3
"""Figure for Discovery #7 — reasoning collapse: pattern-matching vs budget-limited."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/llm_reasoning"
S = json.load(open(os.path.join(OUT, "SIM.json")))

BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spetop" if False else "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16.5, 5.0))
fig.suptitle("Discovery #7: a reasoning 'collapse' can be budget-limited genuine reasoning OR pattern-matching \u2014 "
             "and one 2D measurement tells them apart", fontsize=12.5, y=1.02)

# ---- Panel A: collapse curves ----------------------------------------------
cv = S["curves"]
style = {
    "PM (pattern-matcher)":  (GREY,  "-",  "pattern-matcher (budget-invariant)"),
    "EX budget L=16":        (BLUE,  "-",  "executor, budget L=16"),
    "EX budget L=28":        (GREEN, "-",  "executor, budget L=28"),
    "mixture w=0.5, L=16":   (PURP,  "--", "mixture w=0.5, L=16"),
}
for k, (c, ls, lab) in style.items():
    v = cv[k]
    n = np.array(v["n"])
    axA.plot(n, v["mean"], ls, color=c, lw=2.2, label=lab, zorder=3)
    axA.fill_between(n, v["lo"], v["hi"], color=c, alpha=0.15, zorder=1)
axA.axhline(0.5, color="k", lw=0.8, ls=":", alpha=0.6)
# arrow showing the cliff moves with budget
axA.annotate("", xy=(cv["EX budget L=28"]["nstar"], 0.5), xytext=(cv["EX budget L=16"]["nstar"], 0.5),
             arrowprops=dict(arrowstyle="->", color=VERM, lw=2.0))
axA.text(0.5*(cv["EX budget L=16"]["nstar"]+cv["EX budget L=28"]["nstar"]), 0.56,
         "cliff moves\nwith budget", color=VERM, ha="center", fontsize=9.5, fontweight="bold")
axA.axvline(S["anchors"]["pm_boundary"], color=GREY, lw=1.0, ls="--", alpha=0.7)
axA.text(S["anchors"]["pm_boundary"]-0.3, 0.04, "PM training\nboundary", color=GREY, ha="right", fontsize=8.5)
axA.set_xlabel("problem complexity  n  (reasoning steps)")
axA.set_ylabel("accuracy")
axA.set_title("A. Both mechanisms collapse \u2014\nbut only the executor's cliff moves with budget", fontsize=11)
axA.set_ylim(-0.02, 1.02)
axA.legend(frameon=False, fontsize=9, loc="upper right")

# ---- Panel B: 2D diagnostic plane ------------------------------------------
pl = S["plane"]
w = np.array(pl["w"]); el = np.array(pl["elasticity"]); ps = np.array(pl["pert_sens"])
sc = axB.scatter(el, ps, c=w, cmap="viridis", s=90, zorder=4, edgecolor="k", linewidth=0.5)
axB.plot(el, ps, "-", color="k", lw=1.0, alpha=0.4, zorder=2)
cb = fig.colorbar(sc, ax=axB, fraction=0.046, pad=0.04)
cb.set_label("executor weight  w", fontsize=10)
# corner labels
axB.annotate("pure pattern-matching\n(GSM-Symbolic-type:\nfragile to surface changes)",
             xy=(el[0], ps[0]), xytext=(0.18, 0.74), fontsize=9, color=GREY,
             arrowprops=dict(arrowstyle="->", color=GREY, lw=1.2))
axB.annotate("pure budget-limited reasoning\n(Illusion-of-Thinking / Hanoi:\ncollapse rescued by more tokens)",
             xy=(el[-1], ps[-1]), xytext=(0.30, 0.12), fontsize=9, color=BLUE,
             arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.2))
axB.set_xlabel("budget-elasticity of the collapse threshold   E_L = dn*/dL")
axB.set_ylabel("surface-perturbation sensitivity   S_\u03b4")
axB.set_title("B. The two camps sit on orthogonal axes;\nmixtures trace the curve between them", fontsize=11)
axB.set_xlim(-0.05, 1.05); axB.set_ylim(-0.05, 0.9)

# ---- Panel C: budget-rescue experiment -------------------------------------
rc = S["rescue"]
w2 = np.array(rc["w"]); rec = np.array(rc["recovered"])
axC.plot(w2, rec, "-o", color=ORANGE, lw=2.3, ms=5, zorder=3)
axC.fill_between(w2, rc["lo"], rc["hi"], color=ORANGE, alpha=0.18, zorder=1)
axC.plot([0, 1], [0, rec[-1]], ":", color=GREY, lw=1.3, zorder=2, label="proportional to w")
axC.set_xlabel("executor weight  w  (how much the model truly executes)")
axC.set_ylabel("fraction of the collapse recovered\nby doubling the output budget (L: %d\u2192%d)" % (S["params"]["L1"], S["params"]["L2"]))
axC.set_title("C. 'Double the tokens' is a measurement:\nrecovered fraction \u221d executor weight w", fontsize=11)
axC.set_xlim(-0.03, 1.03); axC.set_ylim(-0.02, 0.6)
axC.legend(frameon=False, fontsize=9, loc="upper left")

fig.tight_layout(rect=[0, 0, 1, 0.98])
fig.savefig(os.path.join(OUT, "fig_reason.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_reason.png"))
