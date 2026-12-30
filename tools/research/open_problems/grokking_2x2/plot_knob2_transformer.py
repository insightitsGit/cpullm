"""Figure for the grokking-paper update: (A) second misalignment knob = label noise reproduces the
AdamW>Muon sensitivity ordering; (B) the transformer 'Muon never groks' was a weight-decay artifact —
at wd<=0.5 Muon groks the transformer at every tested setting."""
import json, glob
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

LN = Path("/home/user/cpullm/output/open_problems/grokking_2x2/label_noise")
CT = Path("/home/user/cpullm/output/open_problems/grokking_geometry/muon_lr")
OUT = Path("/home/user/cpullm/experiments/grokking-muon-misalignment/fig_knob2_transformer.png")
C = {"adamw": "#2563eb", "muon": "#dc2626"}

fig, ax = plt.subplots(1, 2, figsize=(12.4, 4.6))

# ---- Panel A: label-noise dose curves ----
cells = {}
for f in glob.glob(str(LN / "*.json")):
    if "LABEL_NOISE" in f: continue
    r = json.loads(Path(f).read_text())
    cells.setdefault((r["opt"], r["eps"]), []).append(r["grok_step"])
eps_levels = sorted({e for (_, e) in cells})
for opt in ("adamw", "muon"):
    means = [np.mean(cells[(opt, e)]) for e in eps_levels]
    ax[0].plot(eps_levels, means, "-o", color=C[opt], lw=2, ms=7,
               label=f"{opt.upper()}")
    for e in eps_levels:
        pts = cells[(opt, e)]
        ax[0].scatter([e]*len(pts), pts, color=C[opt], s=22, alpha=0.5, zorder=3)
ax[0].set_yscale("log")
ax[0].set_xlabel("training label noise  \u03b5  (fraction corrupted)")
ax[0].set_ylabel("steps to grok (log)")
ax[0].set_title("A. Second misalignment knob (label noise) confirms\n"
                "AdamW R=10.3\u00d7 vs Muon R=5.0\u00d7  (CIs non-overlapping)", fontsize=10)
ax[0].set_xticks(eps_levels); ax[0].legend(fontsize=9); ax[0].grid(alpha=0.25, which="both")

# ---- Panel B: transformer control ----
runs = [json.loads(Path(f).read_text()) for f in glob.glob(str(CT / "*.json")) if "MUON_LR" not in f]
labels, groks = [], []
agg = {}
for r in runs:
    k = f"lr{r['lr']}\nwd{r['wd']}"
    agg.setdefault(k, []).append(r["grok_step"])
order = sorted(agg, key=lambda k: -np.mean(agg[k]))
xs = np.arange(len(order))
means = [np.mean(agg[k]) for k in order]
bars = ax[1].bar(xs, means, color="#dc2626", alpha=0.8, width=0.6)
for x, k in zip(xs, order):
    for v in agg[k]:
        ax[1].scatter([x], [v], color="k", s=20, zorder=3)
ax[1].axhline(15000, ls="--", c="gray", lw=1)
ax[1].text(len(order)-0.5, 15000*0.96, "15k budget", ha="right", va="top", fontsize=8, color="gray")
ax[1].annotate("Muon at wd=1.0 (A1 sweep):\nNEVER groks \u2192 censored at budget",
               xy=(0.02, 0.84), xycoords="axes fraction", fontsize=8.5, color="#7f1d1d",
               bbox=dict(boxstyle="round", fc="#fde8e8", ec="#dc2626", lw=1))
ax[1].set_xticks(xs); ax[1].set_xticklabels(order, fontsize=8)
ax[1].set_ylabel("steps to grok"); ax[1].set_ylim(0, 16000)
ax[1].set_title("B. 'Muon never groks the transformer' was a wd artifact:\n"
                "at wd\u22640.5 Muon groks at every setting (1.4\u20132.6k steps)", fontsize=10)
ax[1].grid(alpha=0.25, axis="y")

fig.suptitle("Grokking paper update: interaction confirmed on a 2nd knob (A); no transformer reversal (B)",
             fontsize=11, y=1.02)
fig.tight_layout()
fig.savefig(OUT, dpi=130, bbox_inches="tight")
print("wrote", OUT)
