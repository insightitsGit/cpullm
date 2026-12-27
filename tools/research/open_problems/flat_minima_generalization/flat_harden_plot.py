#!/usr/bin/env python3
"""Discovery #10 hardening figure."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/flat_minima_generalization"
H = json.load(open(os.path.join(OUT, "HARDEN.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 4.9))
fig.suptitle("Discovery #10 hardening: decoupling is architecture-robust, the bound is quantitative, and invariance (not luck) drives it",
             fontsize=12.2, y=1.02)

# ---- H1: architecture robustness ----
H1 = H["H1_architecture"]
names = [("2layer_w6","2-layer\nwidth 6"), ("2layer_w20","2-layer\nwidth 20"), ("3layer_10_8","3-layer\n10-8")]
x = np.arange(len(names)); w = 0.2
rt = [H1[k]["corr_raw_trained"]   for k,_ in names]
ra = [H1[k]["corr_raw_attacked"]  for k,_ in names]
at = [H1[k]["corr_adapt_trained"] for k,_ in names]
aa = [H1[k]["corr_adapt_attacked"]for k,_ in names]
axA.bar(x-1.5*w, rt, w, color=BLUE,  label="raw · trained", edgecolor="white")
axA.bar(x-0.5*w, ra, w, color=BLUE,  alpha=0.4, hatch="//", label="raw · attacked", edgecolor="white")
axA.bar(x+0.5*w, at, w, color=GREEN, label="adaptive · trained", edgecolor="white")
axA.bar(x+1.5*w, aa, w, color=GREEN, alpha=0.4, hatch="//", label="adaptive · attacked", edgecolor="white")
axA.set_xticks(x); axA.set_xticklabels([n for _,n in names], fontsize=9)
axA.set_ylabel("correlation with generalization error"); axA.set_ylim(0, 0.9)
axA.axhline(0, color="#333", lw=0.8)
axA.set_title("H1. Architecture-robust: raw collapses under\nattack, adaptive immune (incl. depth 3)", fontsize=10.5)
axA.legend(frameon=False, fontsize=7.6, ncol=1, loc="upper right")

# ---- H2: the falsifiable bound ----
im = np.array(H["H2_bound"]["imbalance"]); de = np.array(H["H2_bound"]["rel_discrepancy"])
axB.scatter(im, de, s=20, color=VERM, alpha=0.5, edgecolor="none")
xs = np.logspace(np.log10(max(im.min(),1e-3)), np.log10(im.max()), 50)
sl = H["H2_bound"]["loglog_slope"]; ic = H["H2_bound"]["loglog_r2"]
coef = np.polyfit(np.log10(im+1e-6), np.log10(de+1e-6), 1)
axB.plot(xs, 10**(coef[1]) * xs**coef[0], "-", color="#333", lw=1.6)
axB.set_xscale("log"); axB.set_yscale("log")
axB.set_xlabel("injected imbalance  (gauge coordinate)")
axB.set_ylabel("|$S_{\\mathrm{raw}}-S_{\\mathrm{balanced}}$| / $S_{\\mathrm{balanced}}$")
axB.set_title(f"H2. Falsifiable bound: raw-vs-balanced gap\ntracks imbalance (log-log slope {sl:+.2f}, R\u00b2={ic:.2f})", fontsize=10.5)
axB.xaxis.set_minor_locator(plt.NullLocator())

# ---- H3: invariance is what matters ----
tr = H["H3_invariance"]["trained"]; at3 = H["H3_invariance"]["attacked"]
labs = ["raw", "adaptive\n(scale-inv.)", "decoy\n(global-norm)"]
cols = [BLUE, GREEN, PURP]
xp = np.arange(3); w2 = 0.36
trv = [tr["raw"], tr["adapt"], tr["decoy"]]
atv = [at3["raw"], at3["adapt"], at3["decoy"]]
axC.bar(xp-w2/2, trv, w2, color=cols, label="trained", edgecolor="white")
axC.bar(xp+w2/2, atv, w2, color=cols, alpha=0.4, hatch="//", label="attacked", edgecolor="white")
axC.axhline(0, color="#333", lw=0.8)
axC.set_xticks(xp); axC.set_xticklabels(labs, fontsize=9)
axC.set_ylabel("correlation with generalization error"); axC.set_ylim(-0.03, 0.65)
axC.set_title("H3. Invariance, not luck: only the scale-invariant\nmeasure survives; the decoy fails like raw", fontsize=10.5)
for i,(t,a) in enumerate(zip(trv, atv)):
    axC.text(i-w2/2, t+0.01, f"{t:+.2f}", ha="center", fontsize=7.8)
    axC.text(i+w2/2, a+0.01, f"{a:+.2f}", ha="center", fontsize=7.8)
axC.legend(frameon=False, fontsize=8.4, loc="upper center")

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_flat_harden.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_flat_harden.png"))
