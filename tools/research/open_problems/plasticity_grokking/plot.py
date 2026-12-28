#!/usr/bin/env python3
"""Figure for the plasticity x grokking mechanism discriminator (v3 + eRank collapse trace)."""
import json
from pathlib import Path
from statistics import mean
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path("/home/user/cpullm/output/open_problems/plasticity_grokking")
OK = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73", "red": "#D55E00",
      "grey": "#999999", "black": "#000000"}
plt.rcParams.update({"font.family": "serif", "font.size": 11})

v3 = json.loads((OUT / "PG_v3.json").read_text())
res = v3["results"]


def mg(c):
    xs = [r["grok_step"] for r in res if r["cond"] == c and r["grok_step"] is not None]
    return mean(xs) if xs else 0


conds = ["fresh", "depleted", "depleted_elr", "depleted_rank"]
labels = ["fresh", "depleted\n(87–98% dead)", "depleted\n+ ELR re-warm", "depleted\n+ rank-reset"]
vals = [mg(c) for c in conds]
colors = [OK["grey"], OK["red"], OK["blue"], OK["orange"]]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2))

# Panel A: discriminator bars
bars = ax1.bar(range(4), vals, color=colors, edgecolor="black", linewidth=0.6, width=0.68)
ax1.axhline(vals[0], ls="--", lw=1, color=OK["grey"])
for i, v in enumerate(vals):
    ax1.text(i, v + 40, f"{int(v)}", ha="center", va="bottom", fontsize=10)
ax1.set_xticks(range(4)); ax1.set_xticklabels(labels, fontsize=9)
ax1.set_ylabel("grok-step (lower = grokked sooner)")
ax1.set_title("A. Which lever rescues grokking after plasticity loss?", fontsize=11)
ax1.set_ylim(0, max(vals) * 1.18)
ax1.spines[["top", "right"]].set_visible(False)

# Panel B: effective-rank collapse through depletion (v3 depleted, seed 0)
dep = [r for r in res if r["cond"] == "depleted"]
tr = dep[0]["depletion_erank_trace"]
ax2.plot(range(1, len(tr) + 1), tr, "-o", color=OK["red"], ms=4, lw=1.6)
ax2.set_xlabel("continual random-label round")
ax2.set_ylabel("effective rank (participation ratio)")
ax2.set_title("B. Random-label depletion collapses effective rank", fontsize=11)
ax2.set_ylim(0, max(tr) * 1.1)
ax2.spines[["top", "right"]].set_visible(False)
ax2.annotate(f"{tr[0]:.0f} → {tr[-1]:.0f}", xy=(len(tr), tr[-1]), xytext=(len(tr) * 0.55, max(tr) * 0.5),
             fontsize=10, color=OK["red"])

fig.tight_layout()
fig.savefig(OUT / "fig_plasticity_discriminator.png", dpi=150, bbox_inches="tight")
print("wrote", OUT / "fig_plasticity_discriminator.png")
