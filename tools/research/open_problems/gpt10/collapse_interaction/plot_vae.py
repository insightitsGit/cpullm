"""VAE/MNIST hardening figure: real-net confirmation that collapse accelerators saturate."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[5] / "output" / "open_problems" / "gpt10" / "collapse_interaction"
res = json.load(open(OUT / "VAE_HARDEN.json"))
s = res["summary"]["aucloss"]          # floor-robust primary metric
cells = ["neither", "A_only", "B_only", "both"]
labels = ["neither", "replacement\nonly", "finite-samp\nonly", "both"]
means = s["means"]
base = means["neither"]
add_pred = base + s["dA"] + s["dB"]

fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))

vals = [means[c] for c in cells]
ax[0].bar(range(4), vals, color=["#9aa0a6", "#d1495b", "#edae49", "#30638e"])
ax[0].axhline(add_pred, ls="--", c="k", lw=1.3)
ax[0].text(3, add_pred + 0.08, f"additive prediction = {add_pred:.2f}", ha="right", fontsize=9)
ax[0].annotate("", xy=(3, means["both"]), xytext=(3, add_pred),
               arrowprops=dict(arrowstyle="<->", color="#30638e"))
ax[0].text(3.05, (means["both"] + add_pred) / 2, f" sub-additive\n gap {add_pred-means['both']:.2f}",
           fontsize=9, color="#30638e", va="center")
ax[0].set_xticks(range(4)); ax[0].set_xticklabels(labels)
ax[0].set_ylabel("collapse  (diversity-decay AUC loss)")
ax[0].set_title("VAE/MNIST: accelerators saturate (real net)")

for name, off, col in [("aucloss", -0.18, "#30638e"), ("endpoint", 0.18, "#d1495b")]:
    si = res["summary"][name]
    inter = si["interaction_mean"]; ci = si["interaction_ci95"]
    ax[1].errorbar([off], [inter], yerr=[[inter - ci[0]], [ci[1] - inter]], fmt="o",
                   color=col, capsize=6, ms=9, label=f"{name}: {inter:.2f} [{ci[0]:.2f},{ci[1]:.2f}]")
ax[1].axhline(0, c="k", lw=1)
ax[1].set_xlim(-1, 1); ax[1].set_xticks([])
ax[1].set_ylabel("interaction  dAB − (dA + dB)")
ax[1].set_title("Interaction < 0 on both metrics")
ax[1].legend(fontsize=8, loc="lower center")
ax[1].text(0.0, 0.1, "additive (null)", fontsize=8, color="#888", ha="center")

m = res["meta"]
fig.suptitle(f"Real-net hardening: VAE/MNIST, replacement × finite-sampling "
             f"(matched gen-0, n={s and res['summary']['n_seeds']} seeds)", fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.96])
fig.savefig(OUT / "fig_vae_harden.png", dpi=150)
print("wrote", OUT / "fig_vae_harden.png")
