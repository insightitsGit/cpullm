"""Figure for the collapse-accelerator interaction prototype (T3)."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[5] / "output" / "open_problems" / "gpt10" / "collapse_interaction"
res = json.load(open(OUT / "RESULT.json"))
s = res["summary"]
cells = ["neither", "A_only", "B_only", "both"]
labels = ["neither", "selection\nonly", "finite-samp\nonly", "both"]
eff = s["mean_eff_lost"]
base = eff["neither"]

fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))

# panel 1: observed collapse per cell + additive prediction for 'both'
vals = [eff[c] for c in cells]
ax[0].bar(range(4), vals, color=["#9aa0a6", "#d1495b", "#edae49", "#30638e"])
add_pred = base + s["dA"] + s["dB"]
ax[0].axhline(add_pred, ls="--", c="k", lw=1.3)
ax[0].text(3, add_pred + 0.05, f"additive prediction = {add_pred:.2f}", ha="right", fontsize=9)
ax[0].annotate("", xy=(3, eff["both"]), xytext=(3, add_pred),
               arrowprops=dict(arrowstyle="<->", color="#30638e"))
ax[0].text(3.05, (eff["both"] + add_pred) / 2, f" sub-additive\n gap {add_pred-eff['both']:.2f}",
           fontsize=9, color="#30638e", va="center")
ax[0].set_xticks(range(4)); ax[0].set_xticklabels(labels)
ax[0].set_ylabel("collapse  (effective modes lost, gen0→gen15)")
ax[0].set_title("Two accelerators saturate, not compound")

# panel 2: interaction estimate with 95% CI
inter = s["interaction_mean"]; ci = s["interaction_ci95"]
ax[1].axhline(0, c="k", lw=1)
ax[1].errorbar([0], [inter], yerr=[[inter - ci[0]], [ci[1] - inter]], fmt="o",
              color="#30638e", capsize=6, ms=9)
ax[1].set_xlim(-1, 1); ax[1].set_xticks([])
ax[1].set_ylabel("interaction  dAB − (dA + dB)")
ax[1].set_title(f"Interaction = {inter:.2f}  (95% CI [{ci[0]:.2f}, {ci[1]:.2f}])")
ax[1].text(0.1, inter, "  sub-additive\n  (CI excludes 0)", va="center", fontsize=9)
ax[1].annotate("super-additive\n(compounding)", xy=(0, 0.3), fontsize=8, color="#888", ha="center")
ax[1].annotate("additive (null)", xy=(0, 0.02), fontsize=8, color="#888", ha="center")

fig.suptitle(f"Model-collapse accelerators combine SUB-additively (n={s['n_seeds']} seeds, minimal recursive-GMM)",
             fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.96])
fig.savefig(OUT / "fig_collapse_interaction.png", dpi=150)
print("wrote", OUT / "fig_collapse_interaction.png")
