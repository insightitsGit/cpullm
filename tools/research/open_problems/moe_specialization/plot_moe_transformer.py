"""Transformer-MoE hardening figure: (A) salience-takeover curves in a real transformer router
(content & full expert modes), (B) clean control task-cost gap (near-perfect vs failed), (C) balancing
reduces geometry capture without task gain."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("/home/user/cpullm/output/open_problems/moe_specialization")
r = json.load(open(OUT / "MOE_TRANSFORMER_RESULT.json"))
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
colmode = {"content": "#7c3aed", "full": "#0891b2"}

# A: salience-takeover curves, both modes
for es in ("content", "full"):
    sw = r[es]["salience_sweep"]; sgs = sorted(sw, key=float)
    x = [float(s) for s in sgs]
    gp = [sw[s]["geom_pref"]["mean"] for s in sgs]
    lo = [sw[s]["geom_pref"]["ci95"][0] for s in sgs]; hi = [sw[s]["geom_pref"]["ci95"][1] for s in sgs]
    ax[0].errorbar(x, gp, yerr=[np.array(gp)-np.array(lo), np.array(hi)-np.array(gp)],
                   fmt="-o", color=colmode[es], lw=2, capsize=4, ms=6, label=f"experts see {es}")
ax[0].axhline(0, c="k", lw=1); ax[0].axvline(1.0, ls=":", c="gray")
ax[0].text(1.03, 0.1, "matched\nsalience", fontsize=8, color="gray")
ax[0].set_xscale("log", base=2); ax[0].set_xticks(x); ax[0].set_xticklabels(x)
ax[0].set_xlabel("geometry cue salience  sep_g  (domain fixed 1.0)")
ax[0].set_ylabel("geometry preference\nMI(expert;geometry) \u2212 MI(expert;domain)")
ax[0].set_title("A. Salience-takeover replicates in a transformer MoE\n(domain-favoring at matched salience)", fontsize=10)
ax[0].legend(fontsize=8); ax[0].grid(alpha=0.25)

# B: control task-cost gap
labels, vals, cols = [], [], []
for es in ("content", "full"):
    c = r[es]["controls"]
    labels += [f"{es}\ndomain-dom", f"{es}\ngeom-dom"]
    vals += [c["domain_dominant"]["task_mse"]["mean"], c["geometry_dominant"]["task_mse"]["mean"]]
    cols += ["#2563eb", "#dc2626"]
ax[1].bar(range(len(vals)), vals, color=cols, alpha=0.85)
ax[1].axhline(1.0, ls="--", c="gray", lw=1); ax[1].text(0, 1.01, "domain-blind baseline", fontsize=8, color="gray")
ax[1].set_xticks(range(len(labels))); ax[1].set_xticklabels(labels, fontsize=7.5)
ax[1].set_ylabel("task MSE (lower = better)")
ax[1].set_title("B. Clean routing \u2192 near-perfect (0.003);\ngeometry-locked \u2192 failure (0.68)", fontsize=10)
ax[1].grid(alpha=0.25, axis="y")

# C: balancing effect on geom_pref (geo-salient), both modes
xx = np.arange(2); be = []
for i, es in enumerate(("content", "full")):
    g = r[es]["grid_2x2"]
    off = g["geo_salient_bal0"]["geom_pref"]["mean"]; on = g["geo_salient_bal1"]["geom_pref"]["mean"]
    ax[2].bar(i-0.17, off, 0.34, color="#0891b2", alpha=0.85, label="balancing off" if i == 0 else None)
    ax[2].bar(i+0.17, on, 0.34, color="#f59e0b", alpha=0.85, label="balancing on" if i == 0 else None)
    eff = r[es]["balancing_effect"]["geo_salient"]
    ax[2].text(i, 0.045, f"\u0394{eff['mean']:+.2f}\nCI{eff['ci95']}", ha="center", fontsize=7, color="#333")
ax[2].axhline(0, c="k", lw=1); ax[2].set_ylim(top=max(0.16, ax[2].get_ylim()[1]))
ax[2].set_xticks(xx); ax[2].set_xticklabels(["content", "full"])
ax[2].set_xlabel("expert capacity mode (geometry-salient regime)")
ax[2].set_ylabel("geometry preference")
ax[2].set_title("C. Balancing reduces geometry capture\n(full mode) \u2014 task MSE unchanged", fontsize=10)
ax[2].legend(fontsize=8); ax[2].grid(alpha=0.25, axis="y")

fig.suptitle("Transformer-MoE hardening: the salience-greedy mechanism replicates, the router is mildly "
             "domain-favoring at matched salience, and geometry capture is costly only when geometry dominates",
             fontsize=10.5, y=1.02)
fig.tight_layout()
fig.savefig(OUT / "fig_moe_transformer.png", dpi=130, bbox_inches="tight")
print("wrote", OUT / "fig_moe_transformer.png")
