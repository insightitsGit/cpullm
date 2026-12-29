"""Dose-response interaction surface + multi-metric figure (reviewer response)."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[5] / "output" / "open_problems" / "gpt10" / "collapse_interaction"
r = json.load(open(OUT / "ROBUSTNESS.json"))
s = r["dose_response_surface"]
Qs = s["Qs"][1:]            # selection doses (exclude 1.0=off)
Ms = s["Ms"][1:]            # finite-sampling doses (exclude 2000=off)
grid = {(c["keep_frac"], c["M"]): c for c in s["cells"]}

fig, ax = plt.subplots(1, 2, figsize=(11, 4.3))

# panel 1: interaction heatmap over dose grid; mark significant (CI<0) cells
Z = np.array([[grid[(q, M)]["interaction"] for M in Ms] for q in Qs])
sig = np.array([[grid[(q, M)]["ci95"][1] < 0 for M in Ms] for q in Qs])
im = ax[0].imshow(Z, cmap="RdBu", vmin=-1, vmax=1, aspect="auto")
ax[0].set_xticks(range(len(Ms))); ax[0].set_xticklabels([f"M={m}" for m in Ms])
ax[0].set_yticks(range(len(Qs))); ax[0].set_yticklabels([f"keep={q}" for q in Qs])
ax[0].set_xlabel("finite-sampling strength (smaller M → stronger)")
ax[0].set_ylabel("selection strength (smaller keep → stronger)")
for i, q in enumerate(Qs):
    for j, M in enumerate(Ms):
        c = grid[(q, M)]
        star = "*" if c["ci95"][1] < 0 else ""
        ax[0].text(j, i, f"{c['interaction']:+.2f}{star}", ha="center", va="center",
                   fontsize=8.5, color="k")
ax[0].set_title("Interaction surface (GMM)\n* = sub-additive (95% CI < 0)")
fig.colorbar(im, ax=ax[0], fraction=0.046, label="interaction dAB−(dA+dB)")

# panel 2: multi-metric interaction at base dose
mm = r["multi_metric"]["metrics"]
names = ["eff", "cov", "ent", "tail"]
labels = ["eff-modes", "modes-covered", "entropy", "tail-mode count"]
inters = [mm[n]["interaction"] for n in names]
errs = [[mm[n]["interaction"] - mm[n]["ci95"][0] for n in names],
        [mm[n]["ci95"][1] - mm[n]["interaction"] for n in names]]
cols = ["#30638e" if mm[n]["ci95"][1] < 0 else "#9aa0a6" for n in names]
ax[1].bar(range(4), inters, color=cols)
ax[1].errorbar(range(4), inters, yerr=errs, fmt="none", ecolor="k", capsize=4)
ax[1].axhline(0, c="k", lw=1)
ax[1].set_xticks(range(4)); ax[1].set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
ax[1].set_ylabel("interaction dAB−(dA+dB)")
jt = r["rare_mode_overlap"]["mean_jaccard_tail_modes"]
ax[1].set_title(f"Multi-metric @ strong dose (q=0.5, M=250)\ntail-mode overlap (A vs B) Jaccard={jt:.2f}")

fig.tight_layout()
fig.savefig(OUT / "fig_robustness.png", dpi=150)
print("wrote", OUT / "fig_robustness.png")
