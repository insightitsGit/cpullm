"""Figure for the MoE geometry-vs-domain result: (A) salience-takeover curve (no bias at matched
salience), (B) task cost of geometry-capture (controls + sweep MSE), (C) balancing breaks the geometry
lock without a task gain."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("/home/user/cpullm/output/open_problems/moe_specialization")
r = json.load(open(OUT / "MOE_RESULT.json"))

fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))

# A: salience-takeover curve
sw = r["salience_sweep"]; sgs = sorted(sw, key=float)
x = [float(s) for s in sgs]
gp = [sw[s]["geom_pref"]["mean"] for s in sgs]
lo = [sw[s]["geom_pref"]["ci95"][0] for s in sgs]
hi = [sw[s]["geom_pref"]["ci95"][1] for s in sgs]
ax[0].errorbar(x, gp, yerr=[np.array(gp)-np.array(lo), np.array(hi)-np.array(gp)],
               fmt="-o", color="#7c3aed", lw=2, capsize=4, ms=7)
ax[0].axhline(0, c="k", lw=1)
ax[0].axvline(1.0, ls=":", c="gray"); ax[0].text(1.03, min(gp), "matched\nsalience", fontsize=8, color="gray")
ax[0].set_xscale("log", base=2); ax[0].set_xticks(x); ax[0].set_xticklabels(x)
ax[0].set_xlabel("geometry cue salience  sep_g  (domain fixed at 1.0)")
ax[0].set_ylabel("geometry preference\nMI(expert;geometry) \u2212 MI(expert;domain)")
ax[0].set_title("A. Routing is salience-greedy, not geometry-biased\n(no bias at matched salience; CI incl. 0)", fontsize=10)
ax[0].grid(alpha=0.25)

# B: task cost of geometry capture (controls + sweep MSE)
ctrl = r["controls"]
names = ["domain\ndominant", "sep_g\n0.5", "1.0", "2.0", "4.0", "geometry\ndominant"]
mses = [ctrl["domain_dominant(sep_g0.5,sep_d8)"]["task_mse"]["mean"]] + \
       [sw[s]["task_mse"]["mean"] for s in sgs] + \
       [ctrl["geometry_dominant(sep_g8,sep_d0.5)"]["task_mse"]["mean"]]
cols = ["#2563eb"] + ["#9ca3af"]*4 + ["#dc2626"]
ax[1].bar(range(len(mses)), mses, color=cols, alpha=0.85)
ax[1].axhline(1.0, ls="--", c="gray", lw=1); ax[1].text(0, 1.01, "domain-blind baseline", fontsize=8, color="gray")
ax[1].set_xticks(range(len(names))); ax[1].set_xticklabels(names, fontsize=8)
ax[1].set_ylabel("task MSE (lower = better)")
ax[1].set_title("B. Salient-but-useless geometry capture\ncosts the task (0.39 \u2192 0.80)", fontsize=10)
ax[1].grid(alpha=0.25, axis="y")

# C: balancing breaks geometry lock, no task gain
g = r["grid_2x2"]
labels = ["matched", "geo-salient"]
off = [g["matched_bal0"]["geom_pref"]["mean"], g["geo_salient_bal0"]["geom_pref"]["mean"]]
on = [g["matched_bal1"]["geom_pref"]["mean"], g["geo_salient_bal1"]["geom_pref"]["mean"]]
xx = np.arange(2); w = 0.35
ax[2].bar(xx-w/2, off, w, label="balancing off", color="#0891b2", alpha=0.85)
ax[2].bar(xx+w/2, on, w, label="balancing on", color="#f59e0b", alpha=0.85)
ax[2].axhline(0, c="k", lw=1)
# annotate task MSE
for i, k0, k1 in ((0, "matched_bal0", "matched_bal1"), (1, "geo_salient_bal0", "geo_salient_bal1")):
    ax[2].text(i-w/2, off[i]+0.01, f"mse\n{g[k0]['task_mse']['mean']:.2f}", ha="center", fontsize=7)
    ax[2].text(i+w/2, on[i]+0.01, f"mse\n{g[k1]['task_mse']['mean']:.2f}", ha="center", fontsize=7)
ax[2].set_xticks(xx); ax[2].set_xticklabels(labels)
ax[2].set_ylabel("geometry preference")
ax[2].set_title("C. Balancing breaks the geometry lock (\u22120.22)\nbut task MSE doesn't improve", fontsize=10)
ax[2].legend(fontsize=8); ax[2].grid(alpha=0.25, axis="y")

fig.suptitle("MoE routing follows input salience, not task-utility: geometry capture is a salience effect, "
             "and balancing disperses it without restoring useful specialization", fontsize=10.5, y=1.02)
fig.tight_layout()
fig.savefig(OUT / "fig_moe.png", dpi=130, bbox_inches="tight")
print("wrote", OUT / "fig_moe.png")
