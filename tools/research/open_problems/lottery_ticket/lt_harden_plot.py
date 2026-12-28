#!/usr/bin/env python3
"""Discovery #13 hardening figure."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/lottery_ticket"
S = json.load(open(os.path.join(OUT, "LT_HARDEN.json")))
D = json.load(open(os.path.join(OUT, "LT.json")))   # discovery (one-shot MLP) for contrast
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #13 hardening: mask dominance survives iterative pruning and a CNN; 'init = sign' holds for the MLP, is magnitude-led for the CNN",
             fontsize=10.7, y=1.02)

# H1: IMP variant accuracies
m = S["H1"]["mean"]
labs = ["winning", "same-sign", "reinit", "random\nmask"]
vals = [m["winning"], m["same_sign"], m["reinit"], m["rand_mask"]]
axA.bar(range(4), vals, color=[BLUE, GREEN, ORANGE, VERM], edgecolor="white", width=0.62)
for i, v in enumerate(vals): axA.text(i, v + 0.002, f"{v:.3f}", ha="center", fontsize=8.5)
axA.set_xticks(range(4)); axA.set_xticklabels(labs, fontsize=9)
axA.set_ylim(min(vals) - 0.02, max(vals) + 0.02)
axA.set_ylabel("test accuracy")
axA.set_title(f"H1. Iterative magnitude pruning (sparsity {S['H1']['sparsity']:.2f})\nmask +{S['H1']['mask_gain']:.3f}, sign +{S['H1']['sign_gain']:.3f}, magnitude {S['H1']['magnitude_gain']:+.3f}", fontsize=9.8)

# H2: sign-shuffle curve
f = [c[0] for c in S["H2"]["curve"]]; acc = [c[1] for c in S["H2"]["curve"]]
axB.plot(f, acc, "-o", color=GREEN, lw=2, ms=7)
axB.set_xlabel("fraction of init signs flipped"); axB.set_ylabel("test accuracy")
axB.set_title("H2. Sign-shuffle control: flipping the init's signs\n(keeping magnitudes) degrades the ticket \u2192 sign carries it", fontsize=9.8)
axB.annotate("original\nsigns", (0.0, acc[0]), textcoords="offset points", xytext=(10, -2), fontsize=8, color=GREEN)
axB.annotate("random\nsigns", (0.5, acc[-1]), textcoords="offset points", xytext=(-20, 8), fontsize=8, color=GREY)

# H3: decomposition MLP(one-shot, 0.9) vs CNN(0.9)
mlp90 = next(s for s in D["summary"] if abs(s["sparsity"] - 0.9) < 1e-6)
comps = ["mask", "sign", "magnitude"]
mlp_vals = [mlp90["mask_gain"], mlp90["sign_gain"], mlp90["magnitude_gain"]]
cnn_vals = [S["H3"]["mask_gain"], S["H3"]["sign_gain"], S["H3"]["magnitude_gain"]]
x = np.arange(3); w = 0.38
axC.bar(x - w/2, mlp_vals, w, color=GREY, label="MLP (one-shot)", edgecolor="white")
axC.bar(x + w/2, cnn_vals, w, color=BLUE, label="CNN", edgecolor="white")
axC.axhline(0, color="#333", lw=0.6)
axC.set_xticks(x); axC.set_xticklabels(["mask\nstructure", "init\nsign", "init\nmagnitude"])
axC.set_ylabel("accuracy contributed")
axC.set_title("H3. Decomposition at 90% sparsity: mask dominates both;\nthe init residual is sign-led (MLP) vs magnitude-led (CNN)", fontsize=9.8)
axC.legend(frameon=False, fontsize=8.5, loc="upper right")

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_lt_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_lt_harden.png"))
