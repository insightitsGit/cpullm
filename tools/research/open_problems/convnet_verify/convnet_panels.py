#!/usr/bin/env python3
"""Per-discovery single-panel CNN/Fashion-MNIST figures for each article."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/convnet_verify"
S = json.load(open(os.path.join(OUT, "CONV.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})

# ---- E1 (#11)
E1 = S["E1"]; r = E1["rows"]; labs = [x["norm"] for x in r]
sp = [x["speed"] for x in r]; ml = [x["max_lr"] for x in r]
fig, ax = plt.subplots(figsize=(6.6, 4.4)); x = np.arange(2); w = 0.38
ax.bar(x - w/2, sp, w, color=GREY, label="steps to fit")
ax.set_xticks(x); ax.set_xticklabels(labs); ax.set_ylabel("steps to fit (lower = faster)", color=GREY)
ax.tick_params(axis="y", colors=GREY)
a2 = ax.twinx(); a2.bar(x + w/2, ml, w, color=BLUE); a2.set_ylabel("max stable LR", color=BLUE)
a2.tick_params(axis="y", colors=BLUE); a2.spines["top"].set_visible(False)
ax.set_title("CNN on Fashion-MNIST: BatchNorm trains ~2\u00d7 faster,\nbut the max-stable-LR lever did not separate here", fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_conv_e1.png"), bbox_inches="tight"); plt.close(fig)

# ---- E2 (#12)
E2 = S["E2"]; r = E2["rows"]; tags = [x["tag"] for x in r]
acc = [x["test_acc"] for x in r]; wn = [x["wnorm"] for x in r]
fig, ax = plt.subplots(figsize=(6.6, 4.4)); x = np.arange(3)
ax.plot(x, acc, "-o", color=GREEN, lw=2, ms=9, label="test accuracy")
ax.set_xticks(x); ax.set_xticklabels(tags); ax.set_ylabel("test accuracy", color=GREEN)
ax.tick_params(axis="y", colors=GREEN)
b2 = ax.twinx(); b2.plot(x, wn, "--s", color=BLUE, lw=1.7, ms=8); b2.set_ylabel("weight norm \u2016w\u2016", color=BLUE)
b2.tick_params(axis="y", colors=BLUE); b2.spines["top"].set_visible(False)
ax.set_title("CNN on Fashion-MNIST: no Adam\u2013SGD gap in this regime\n(Adam\u2248SGD; its norm is higher, but no gap to mediate)", fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_conv_e2.png"), bbox_inches="tight"); plt.close(fig)

# ---- E3 (#13)
E3 = S["E3"]
comps = ["mask", "sign", "magnitude"]; vals = [E3["mask_gain"], E3["sign_gain"], E3["magnitude_gain"]]
fig, ax = plt.subplots(figsize=(6.6, 4.4))
ax.bar(comps, vals, color=[BLUE, ORANGE, PURP]); ax.axhline(0, color="k", lw=0.8)
for i, v in enumerate(vals):
    ax.text(i, v + (0.005 if v >= 0 else -0.013), f"{v:+.3f}", ha="center", fontsize=10)
ax.set_ylabel("test-accuracy contribution")
ax.set_title(f"CNN on Fashion-MNIST ({int(E3['sparsity']*100)}% pruned): mask dominates\n(robust); sign does not transfer; residual is magnitude-led", fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_conv_e3.png"), bbox_inches="tight"); plt.close(fig)
print("wrote fig_conv_e1.png, fig_conv_e2.png, fig_conv_e3.png")
