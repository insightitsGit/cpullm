#!/usr/bin/env python3
"""Figure for the real-scenario CNN/Fashion-MNIST verification of Discoveries #11, #12, #13."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/convnet_verify"
S = json.load(open(os.path.join(OUT, "CONV.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Real-scenario check: a convolutional network on Fashion-MNIST re-tests Discoveries #11, #12, #13 (GPT's review asked for a CNN + harder data)",
             fontsize=10.4, y=1.02)

# E1 BatchNorm
E1 = S["E1"]; r = E1["rows"]; labs = [x["norm"] for x in r]
sp = [x["speed"] for x in r]; ml = [x["max_lr"] for x in r]
x = np.arange(2); w = 0.38
axA.bar(x - w/2, sp, w, color=GREY, label="steps to fit (lower=faster)")
axA.set_xticks(x); axA.set_xticklabels(labs); axA.set_ylabel("steps to fit", color=GREY)
axA.tick_params(axis="y", colors=GREY)
a2 = axA.twinx(); a2.bar(x + w/2, ml, w, color=BLUE, label="max stable LR")
a2.set_ylabel("max stable learning rate", color=BLUE); a2.tick_params(axis="y", colors=BLUE); a2.spines["top"].set_visible(False)
axA.set_title(f"E1 (#11 BatchNorm): BN trains ~2x faster ({'yes' if E1['bn_faster'] else 'no'});\nmax-LR lever did NOT separate here (grid/seed-limited)", fontsize=9.9)

# E2 Adam vs SGD
E2 = S["E2"]; r = E2["rows"]; tags = [x["tag"] for x in r]
acc = [x["test_acc"] for x in r]; wn = [x["wnorm"] for x in r]
x = np.arange(3)
axB.plot(x, acc, "-o", color=GREEN, lw=2, ms=8, label="test accuracy")
axB.set_xticks(x); axB.set_xticklabels(tags); axB.set_ylabel("test accuracy", color=GREEN)
axB.tick_params(axis="y", colors=GREEN)
b2 = axB.twinx(); b2.plot(x, wn, "--s", color=BLUE, lw=1.6, ms=7)
b2.set_ylabel("weight norm ‖w‖", color=BLUE); b2.tick_params(axis="y", colors=BLUE); b2.spines["top"].set_visible(False)
axB.set_title("E2 (#12 Adam vs SGD): no gap in THIS regime \u2014 Adam\u2248SGD\n(Adam's norm is higher, but no gap for it to mediate)", fontsize=9.9)

# E3 lottery decomposition
E3 = S["E3"]; m = E3["mean"]
comps = ["mask", "sign", "magnitude"]; vals = [E3["mask_gain"], E3["sign_gain"], E3["magnitude_gain"]]
cols = [GREEN if v > 0 else GREY for v in vals]
axC.bar(comps, vals, color=[BLUE, ORANGE, PURP])
axC.axhline(0, color="k", lw=0.8)
for i, v in enumerate(vals):
    axC.text(i, v + (0.004 if v >= 0 else -0.012), f"{v:+.3f}", ha="center", fontsize=9)
axC.set_ylabel("test-accuracy contribution")
axC.set_title(f"E3 (#13 Lottery, {int(E3['sparsity']*100)}% pruned): mask dominates (robust);\nsign does NOT transfer to the CNN \u2014 residual is magnitude-led", fontsize=9.9)

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_convnet_verify.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_convnet_verify.png"))
