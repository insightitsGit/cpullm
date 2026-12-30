"""Figure: VAE multi-config robustness of the sub-additive collapse-accelerator interaction.
Interaction (+95% CI) by VAE capacity, both metrics. All CIs below 0 => sub-additive everywhere."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("/home/user/cpullm/output/open_problems/gpt10/collapse_interaction")
d = json.load(open(OUT / "VAE_MULTICONFIG.json"))
cfgs = list(d["configs"].keys())
labels = [f"{c}\nH{d['configs'][c]['H']} Z{d['configs'][c]['Z']}" for c in cfgs]

fig, ax = plt.subplots(figsize=(7.4, 4.6))
metrics = [("aucloss", "#7c3aed", "trajectory AUC-loss (primary)"),
           ("endpoint", "#0891b2", "endpoint loss")]
x = np.arange(len(cfgs)); w = 0.34
for i, (m, col, lab) in enumerate(metrics):
    means = [d["configs"][c][m]["interaction_mean"] for c in cfgs]
    los = [d["configs"][c][m]["interaction_ci95"][0] for c in cfgs]
    his = [d["configs"][c][m]["interaction_ci95"][1] for c in cfgs]
    err = [[mn - lo for mn, lo in zip(means, los)], [hi - mn for mn, hi in zip(means, his)]]
    ax.bar(x + (i - 0.5) * w, means, w, color=col, alpha=0.8, label=lab,
           yerr=err, capsize=4, ecolor="k", error_kw=dict(lw=1.2))
    for xi, mn in zip(x + (i - 0.5) * w, means):
        ax.text(xi, mn - 0.15, f"{mn:+.2f}", ha="center", va="top", fontsize=8, color="white", fontweight="bold")
ax.axhline(0, c="k", lw=1)
ax.text(len(cfgs) - 0.5, 0.12, "additive (0)", ha="right", fontsize=8, color="gray")
ax.set_xticks(x); ax.set_xticklabels(labels)
ax.set_ylabel("interaction  I = d(AB) \u2212 [d(A)+d(B)]\n(negative = sub-additive / saturating)")
ax.set_title("VAE/MNIST robustness: collapse-accelerator interaction is sub-additive\n"
             "across 3 capacities \u00d7 8 seeds (all 95% CIs exclude 0)", fontsize=10.5)
ax.legend(fontsize=8.5, loc="lower left"); ax.grid(alpha=0.25, axis="y")
fig.tight_layout()
fig.savefig(OUT / "fig_vae_multiconfig.png", dpi=130, bbox_inches="tight")
print("wrote", OUT / "fig_vae_multiconfig.png")
