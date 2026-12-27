#!/usr/bin/env python3
"""Discovery #12 figure: the Adam-SGD gap is a tunable consequence of adaptivity, mediated by solution norm."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/adam_sgd_gap"
S = json.load(open(os.path.join(OUT, "ADAM.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #12: the Adam\u2013SGD generalization gap is a tunable consequence of adaptivity, mediated by the solution norm",
             fontsize=11.6, y=1.02)

lin = S["linear"]; mlp = S["mlp"]

# ---- Panel A: linear -- adaptivity dial drives test error AND solution norm ----
a = [r[0] for r in lin["a_curve"]]; te = [r[1] for r in lin["a_curve"]]; wn = [r[2] for r in lin["a_curve"]]
axA.plot(a, te, "-o", color=VERM, lw=2, ms=7, label="test MSE")
axA.set_xlabel("adaptivity  a   (0 = SGD  \u2192  1 = Adam)")
axA.set_ylabel("test MSE", color=VERM); axA.tick_params(axis="y", colors=VERM)
axA.set_title("A. Overparam. linear regression: more adaptivity\n\u2192 larger-norm interpolator \u2192 worse test", fontsize=10.3)
a2 = axA.twinx(); a2.plot(a, wn, "--s", color=BLUE, lw=1.6, ms=6, label="‖w‖")
a2.set_ylabel("solution norm ‖w‖", color=BLUE); a2.tick_params(axis="y", colors=BLUE); a2.spines["top"].set_visible(False)
axA.axhline(lin["wstar_norm"]*0, color="none")
axA.annotate("SGD", (0, te[0]), textcoords="offset points", xytext=(6, 8), fontsize=8.5, color=VERM)
axA.annotate("Adam", (1, te[-1]), textcoords="offset points", xytext=(-30, -2), fontsize=8.5, color=VERM)

# ---- Panel B: MLP -- same story, gap concentrated near full adaptivity ----
am = [r[0] for r in mlp["a_curve"]]; acc = [r[1] for r in mlp["a_curve"]]; wnm = [r[2] for r in mlp["a_curve"]]
axB.plot(am, acc, "-o", color=GREEN, lw=2, ms=7, label="test accuracy")
axB.set_xlabel("adaptivity  a   (0 = SGD  \u2192  1 = Adam)")
axB.set_ylabel("test accuracy", color=GREEN); axB.tick_params(axis="y", colors=GREEN)
axB.set_title("B. Small MLP + nuisance features: SGD-like settings\ngeneralize; full Adam overfits (norm jumps)", fontsize=10.3)
b2 = axB.twinx(); b2.plot(am, wnm, "--s", color=BLUE, lw=1.6, ms=6)
b2.set_ylabel("weight norm ‖w‖", color=BLUE); b2.tick_params(axis="y", colors=BLUE); b2.spines["top"].set_visible(False)
axB.annotate("SGD", (0, acc[0]), textcoords="offset points", xytext=(6, -12), fontsize=8.5, color=GREEN)
axB.annotate("Adam", (1, acc[-1]), textcoords="offset points", xytext=(-32, 6), fontsize=8.5, color=GREEN)

# ---- Panel C: the collapse -- test error is a function of selected norm, not optimizer label ----
rows = lin["rows"]
a_rows = [r for r in rows if r["tag"].startswith("a=")]
wd_rows = [r for r in rows if r["tag"].startswith("AdamW")]
sc = axC.scatter([r["wnorm"] for r in a_rows], [r["test_mse"] for r in a_rows],
                 c=[r["a"] for r in a_rows], cmap="viridis", s=55, edgecolor="white", zorder=3, label="adaptivity sweep")
axC.scatter([r["wnorm"] for r in wd_rows], [r["test_mse"] for r in wd_rows],
            facecolor="none", edgecolor=VERM, s=70, lw=1.4, zorder=2, label="AdamW weight-decay sweep")
cb = fig.colorbar(sc, ax=axC, fraction=0.046, pad=0.04); cb.set_label("adaptivity a", fontsize=9)
axC.set_xlabel("solution norm ‖w‖"); axC.set_ylabel("test MSE")
axC.set_title(f"C. The collapse: every run lands on one curve\ntest error vs ‖w‖  (r = {lin['corr_testmse_wnorm']:+.2f})", fontsize=10.3)
axC.legend(frameon=False, fontsize=8.2, loc="upper left")

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_adam.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_adam.png"))
