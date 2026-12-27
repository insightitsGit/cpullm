#!/usr/bin/env python3
"""Discovery #10 real-network (MNIST) figure."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/flat_minima_generalization"
S = json.load(open(os.path.join(OUT, "MNIST_FLAT.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(15.2, 5.0))
fig.suptitle("Discovery #10 on real networks (MNIST, homogeneous ReLU MLP): the gauge-dependence of sharpness is real, not a toy artifact",
             fontsize=12.0, y=1.02)

inv = S["invariance"]; tr = S["trained"]; at = S["attack"]; bd = S["bound"]

# ---- Panel A: measure-level invariance (sharpness before vs after a function-preserving rescaling) ----
rb = np.array(inv["raw_before"]); ra = np.array(inv["raw_after"])
ab = np.array(inv["adapt_before"]); aa = np.array(inv["adapt_after"])
lo = min(rb.min(), ra.min(), ab.min(), aa.min()) * 0.7
hi = max(rb.max(), ra.max(), ab.max(), aa.max()) * 1.4
axA.plot([lo, hi], [lo, hi], ":", color=GREY, lw=1.2, label="unchanged (y = x)")
axA.scatter(rb, ra, s=34, color=BLUE, alpha=0.8, edgecolor="none", label=f"raw sharpness (median change {inv['raw_med_relchange']*100:.0f}%)")
axA.scatter(ab, aa, s=34, color=GREEN, alpha=0.8, edgecolor="none", label=f"adaptive (median change {inv['adapt_med_relchange']*100:.0f}%)")
axA.set_xscale("log"); axA.set_yscale("log"); axA.set_xlim(lo, hi); axA.set_ylim(lo, hi)
axA.set_xlabel("sharpness before rescaling"); axA.set_ylabel("sharpness after rescaling")
axA.set_title("A. Function-preserving rescaling (\u0394logit\u224810\u207b\u2075):\nraw sharpness moves wildly, adaptive is invariant", fontsize=10.5)
axA.legend(frameon=False, fontsize=8.0, loc="upper left")

# ---- Panel B: raw sharpness predicts the gap, but the link is gauge-fragile ----
raw = np.array(tr["S_raw"]); gap = np.array(tr["gap"])
axB.scatter(raw, gap, s=34, color=BLUE, alpha=0.8, edgecolor="none")
b, a = np.polyfit(raw, gap, 1); xs = np.linspace(raw.min(), raw.max(), 50)
axB.plot(xs, a + b*xs, "-", color=BLUE, lw=1.6)
axB.set_xlabel("raw sharpness $S_{\\mathrm{raw}}$"); axB.set_ylabel("generalization gap (test\u2212train CE)")
axB.set_title(f"B. Raw sharpness predicts the gap (r={tr['corr_raw']:+.2f})\u2014\nbut a gauge move erases it (r\u2192{at['corr_raw']:+.2f})", fontsize=10.5)
axB.annotate(f"same function, same generalization:\nthe Dinh rescaling drops this to r={at['corr_raw']:+.2f}\u00b1{at['corr_raw_sd']:.2f}",
             xy=(0.96, 0.05), xycoords="axes fraction", ha="right", va="bottom",
             fontsize=8.2, color="#333", bbox=dict(boxstyle="round", fc="#fdf0e9", ec="#e5c4ad"))

# ---- Panel C: H2 bound on real nets ----
im = np.array(bd["imbalance"]); de = np.array(bd["rel_discrepancy"])
axC.scatter(im, de, s=20, color=VERM, alpha=0.5, edgecolor="none")
xs = np.logspace(np.log10(max(im.min(), 1e-2)), np.log10(im.max()), 50)
coef = np.polyfit(np.log10(im+1e-6), np.log10(de+1e-9), 1)
axC.plot(xs, 10**coef[1] * xs**coef[0], "-", color="#333", lw=1.6)
axC.set_xscale("log"); axC.set_yscale("log")
axC.set_xlabel("imbalance  (gauge coordinate)")
axC.set_ylabel("|$S_{\\mathrm{raw}}-S_{\\mathrm{balanced}}$| / $S_{\\mathrm{balanced}}$")
axC.set_title(f"C. Imbalance governs gauge inflation on real nets\n(log-log slope {bd['loglog_slope']:+.2f}, R\u00b2={bd['loglog_r2']:.2f})", fontsize=10.5)
axC.xaxis.set_minor_locator(plt.NullLocator())

fig.tight_layout(rect=[0,0,1,0.95])
fig.savefig(os.path.join(OUT, "fig_flat_mnist.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_flat_mnist.png"))
