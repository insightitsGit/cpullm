#!/usr/bin/env python3
"""Discovery #13 figure: the lottery ticket is mostly MASK structure; the init helps only through its SIGN."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/lottery_ticket"
S = json.load(open(os.path.join(OUT, "LT.json")))
summ = S["summary"]
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

sp = [s["sparsity"] for s in summ]
fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #13: a lottery ticket is mostly MASK structure; the initialization helps only through its SIGN, not its exact values",
             fontsize=11.4, y=1.02)

# ---- Panel A: accuracy vs sparsity for each variant ----
axA.axhline(np.mean([s["dense"] for s in summ]), color=GREY, ls=":", lw=1.2, label="dense (unpruned)")
axA.plot(sp, [s["winning"] for s in summ], "-o", color=BLUE, lw=2, ms=6, label="winning mask + original init")
axA.plot(sp, [s["same_sign"] for s in summ], "-^", color=GREEN, lw=1.8, ms=6, label="winning mask + same-sign reinit")
axA.plot(sp, [s["reinit"] for s in summ], "-s", color=ORANGE, lw=1.8, ms=6, label="winning mask + fresh reinit")
axA.plot(sp, [s["rand_mask"] for s in summ], "-v", color=VERM, lw=1.8, ms=6, label="random mask + original init")
axA.set_xlabel("sparsity (fraction pruned)"); axA.set_ylabel("test accuracy")
axA.set_title("A. Winning \u2248 same-sign reinit, both \u226b random mask\n(random mask collapses as sparsity rises)", fontsize=10.2)
axA.legend(frameon=False, fontsize=7.8, loc="lower left")

# ---- Panel B: decomposition of the advantage vs sparsity ----
mask = [s["mask_gain"] for s in summ]; sign = [s["sign_gain"] for s in summ]
magn = [s["magnitude_gain"] for s in summ]
axB.plot(sp, mask, "-o", color=BLUE, lw=2, ms=6, label="mask structure  (winning \u2212 random mask)")
axB.plot(sp, sign, "-^", color=GREEN, lw=2, ms=6, label="init SIGN  (same-sign \u2212 reinit)")
axB.plot(sp, magn, "-s", color=VERM, lw=2, ms=6, label="init MAGNITUDE  (winning \u2212 same-sign)")
axB.axhline(0, color="#333", lw=0.6)
axB.set_xlabel("sparsity (fraction pruned)"); axB.set_ylabel("accuracy contributed")
axB.set_title("B. The mask structure carries the gain and grows\nwith sparsity; magnitude contributes ~0", fontsize=10.2)
axB.legend(frameon=False, fontsize=8.0, loc="upper left")

# ---- Panel C: at high sparsity, split the init's contribution into sign vs magnitude ----
hs = summ[-1]  # 0.97
labels = ["mask\nstructure", "init\nSIGN", "init\nMAGNITUDE"]
vals = [hs["mask_gain"], hs["sign_gain"], hs["magnitude_gain"]]
cols = [BLUE, GREEN, VERM]
axC.bar(labels, vals, color=cols, edgecolor="white", width=0.62)
for i, v in enumerate(vals):
    axC.text(i, v + 0.004, f"+{v:.3f}", ha="center", fontsize=9)
axC.set_ylabel("accuracy contributed")
axC.set_title(f"C. At {int(hs['sparsity']*100)}% sparsity: structure dominates;\nthe init's help is the sign, not the numbers", fontsize=10.2)
axC.set_ylim(0, max(vals) * 1.25)

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_lt.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_lt.png"))
