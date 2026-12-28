#!/usr/bin/env python3
"""Discovery #12 hardening figure."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/adam_sgd_gap"
S = json.load(open(os.path.join(OUT, "ADAM_HARDEN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #12 hardening: the norm-collapse holds on a real MNIST net and under mini-batch noise; controlling the norm closes the gap",
             fontsize=10.9, y=1.02)

# H1 real MNIST
H1 = S["H1"]; a = [c[0] for c in H1["curve"]]; acc = [c[1] for c in H1["curve"]]; wn = [c[2] for c in H1["curve"]]
axA.plot(a, acc, "-o", color=GREEN, lw=2, ms=7, label="test accuracy")
axA.set_xlabel("adaptivity  a   (0=SGD \u2192 1=Adam)"); axA.set_ylabel("test accuracy", color=GREEN)
axA.tick_params(axis="y", colors=GREEN)
axA.set_title(f"H1. Real MNIST (small+label-noise): gap is real,\nnorm tracks it (corr test-err,‖w‖ = {H1['corr_testerr_wnorm']:+.2f})", fontsize=9.9)
a2 = axA.twinx(); a2.plot(a, wn, "--s", color=BLUE, lw=1.6, ms=6); a2.set_yscale("log")
a2.set_ylabel("weight norm ‖w‖ (log)", color=BLUE); a2.tick_params(axis="y", colors=BLUE); a2.spines["top"].set_visible(False)

# H2 norm-matching
H2 = S["H2"]; rows = H2["rows"]; labs = [str(r["l2"]) for r in rows]
te = [r["test_mse"] for r in rows]; wnn = [r["wnorm"] for r in rows]
x = np.arange(len(rows))
axB.plot(x, te, "-o", color=VERM, lw=2, ms=7, label="Adam + explicit L2: test MSE")
axB.axhline(H2["sgd_test_mse"], color=GREEN, ls="--", lw=1.5, label=f"SGD reference ({H2['sgd_test_mse']:.2f})")
axB.set_xticks(x); axB.set_xticklabels(labs, fontsize=8.5); axB.set_xlabel("explicit L2 penalty on Adam")
axB.set_ylabel("test MSE", color=VERM); axB.tick_params(axis="y", colors=VERM)
axB.set_title("H2. Norm-matching (falsifiable): adding L2 to Adam\ndrives test MSE down to SGD \u2014 the gap closes", fontsize=9.9)
axB.annotate(f"‖w‖ {wnn[0]:.1f}\u2192{wnn[1]:.1f}", (1, te[1]), textcoords="offset points", xytext=(6, 20), fontsize=8, color=BLUE)
axB.legend(frameon=False, fontsize=8.3, loc="upper center")

# H3 mini-batch
H3 = S["H3"]; am = [c[0] for c in H3["curve"]]; tem = [c[1] for c in H3["curve"]]; wnm = [c[2] for c in H3["curve"]]
axC.plot(am, tem, "-o", color=VERM, lw=2, ms=7, label="test MSE")
axC.set_xlabel("adaptivity  a   (0=SGD \u2192 1=Adam)"); axC.set_ylabel("test MSE", color=VERM)
axC.tick_params(axis="y", colors=VERM)
axC.set_title(f"H3. Mini-batch (stochastic) gradients:\ncollapse survives (corr test-MSE,‖w‖ = {H3['corr_testmse_wnorm']:+.2f})", fontsize=9.9)
c2 = axC.twinx(); c2.plot(am, wnm, "--s", color=BLUE, lw=1.6, ms=6)
c2.set_ylabel("solution norm ‖w‖", color=BLUE); c2.tick_params(axis="y", colors=BLUE); c2.spines["top"].set_visible(False)

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_adam_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_adam_harden.png"))
