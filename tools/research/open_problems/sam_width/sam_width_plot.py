"""Figure for SAM x width pilot: (1) SAM gain vs width with bootstrap CIs;
(2) base vs SAM test accuracy vs width. CVD-safe Okabe-Ito palette."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "sam_width"
d = json.load(open(OUT / "SAM_WIDTH.json"))
a = json.load(open(OUT / "SAM_WIDTH_ANALYSIS.json"))
widths = d["meta"]["widths"]
BLUE, VERM, GREEN = "#0072B2", "#D55E00", "#009E73"

gain_m = [a["per_width"][str(H)]["mean_gain"] for H in widths]
gain_lo = [a["per_width"][str(H)]["ci"][0] for H in widths]
gain_hi = [a["per_width"][str(H)]["ci"][1] for H in widths]
base = [a["per_width"][str(H)]["base_test"] for H in widths]
sam = [a["per_width"][str(H)]["sam_test"] for H in widths]
x = np.arange(len(widths))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3))

# Panel 1: gain vs width
yerr = [np.array(gain_m) - np.array(gain_lo), np.array(gain_hi) - np.array(gain_m)]
ax1.errorbar(x, np.array(gain_m) * 100, yerr=np.array(yerr) * 100, marker="o",
             color=VERM, lw=2, capsize=4, ms=7, label="SAM gain (test acc)")
ax1.axhline(0, color="#888", lw=1, ls="--")
ax1.set_xticks(x); ax1.set_xticklabels(widths)
ax1.set_xlabel("hidden width H"); ax1.set_ylabel("SAM − base test acc (pp)")
ax1.set_title("SAM's gain is suppressed at narrow width,\nthen plateaus (threshold, not trend)")
ax1.legend(loc="lower right", frameon=False)
ax1.grid(alpha=0.25)
# annotate narrow-vs-wide
nv = a["narrow_vs_wide"]
ax1.annotate(f"H=16: +{gain_m[0]*100:.2f}pp\nH≥32: +{nv['hge32_mean_gain']*100:.2f}pp\nΔ CI [{nv['ci'][0]*100:.2f},{nv['ci'][1]*100:.2f}]pp",
             xy=(0, gain_m[0]*100), xytext=(0.8, 0.30*100 if False else gain_m[0]*100+0.28),
             fontsize=8.5, color="#333",
             bbox=dict(boxstyle="round", fc="#fff", ec="#ccc"))

# Panel 2: base vs sam accuracy
ax2.plot(x, np.array(base) * 100, marker="s", color=BLUE, lw=2, ms=7, label="base (SGD+mom)")
ax2.plot(x, np.array(sam) * 100, marker="o", color=GREEN, lw=2, ms=7, label="SAM")
ax2.set_xticks(x); ax2.set_xticklabels(widths)
ax2.set_xlabel("hidden width H"); ax2.set_ylabel("test accuracy (%)")
ax2.set_title("Both improve with width;\nSAM stays above base throughout")
ax2.legend(loc="lower right", frameon=False)
ax2.grid(alpha=0.25)

fig.suptitle("Combined-method pilot — SAM × width (small-MNIST, MLP, 5 seeds, paired)",
             fontsize=12, y=1.02)
fig.tight_layout()
figp = OUT / "fig_sam_width.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
