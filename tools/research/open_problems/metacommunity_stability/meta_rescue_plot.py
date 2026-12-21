"""Hardening figure: under true local extinction, the rescue effect makes connectivity decisive.
Panel A: persistence vs dispersal for 3 disturbance levels (threshold shifts right).
Panel B: topology fragility under disturbance (star = hub = single point of failure)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "metacommunity_stability"
D = json.load(open(OUT / "META_RESCUE.json"))["cells"]
BLUE, VERM, GREEN, ORANGE, GREY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999"
DS = [0.0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2, 0.5]


def g(tag, M, d, topo, pdist, metric):
    return float(np.mean(D[f"{tag}|M={M}|d={d}|topo={topo}|pdist={pdist}"][metric]))


def xlog(ds): return [d if d > 0 else 0.002 for d in ds]


fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))

# Panel A: persistence vs dispersal, 3 disturbance levels
thresholds = {}
for pdist, col in [(0.0, GREEN), (0.02, ORANGE), (0.1, VERM)]:
    y = [g("H1", 16, d, "complete", pdist, "per") for d in DS]
    ax1.plot(xlog(DS), y, "o-", color=col, lw=2.2, label=f"disturbance p = {pdist}")
    # rescue threshold = smallest d with persistence >= 0.95
    thr = next((d for d, v in zip(DS, y) if v >= 0.95), None)
    thresholds[pdist] = thr
ax1.set_xscale("log")
ax1.set_xlabel("dispersal rate  d  (log)")
ax1.set_ylabel("regional persistence  (fraction of time occupied)")
ax1.set_title("A. With true local extinction, connectivity\nbecomes a survival threshold")
ax1.legend(frameon=False, fontsize=9, title="disturbance frequency", loc="lower right")
ax1.grid(alpha=0.25); ax1.set_ylim(-0.05, 1.08)
ax1.annotate("no extinction:\nconnectivity irrelevant\n(persist ≡ 1)", xy=(0.02, 1.0), xytext=(0.0022, 0.55),
             fontsize=8, color=GREEN)
ax1.annotate("rescue threshold\nrises with disturbance", xy=(0.02, 0.5), xytext=(0.03, 0.18),
             fontsize=8, color=VERM)

# Panel B: topology under disturbance (pdist=0.1), occupancy vs d
DS2 = [0.01, 0.05, 0.2]
for topo, col, mk in [("complete", BLUE, "o"), ("ring", GREEN, "s"),
                      ("random", ORANGE, "^"), ("star", VERM, "D")]:
    if topo == "complete":
        y = [g("H1", 16, d, "complete", 0.1, "occ") for d in DS2]
    else:
        y = [g("H2", 16, d, topo, 0.1, "occ") for d in DS2]
    ax2.plot(DS2, y, marker=mk, color=col, lw=2.2, ms=8, label=topo)
ax2.set_xscale("log")
ax2.set_xlabel("dispersal rate  d  (log)")
ax2.set_ylabel("regional occupancy  (mean fraction of patches alive)")
ax2.set_title("B. Under disturbance, topology matters too:\nthe star (hub) is a single point of failure")
ax2.legend(frameon=False, fontsize=9, title="network")
ax2.grid(alpha=0.25); ax2.set_ylim(-0.05, 1.08)

fig.suptitle("Discovery #4 hardening — the 'connectivity doesn't matter' result is bounded to the "
             "persistence-safe regime; the rescue effect restores it (200 seeds)", fontsize=10.8, y=1.02)
fig.tight_layout()
figp = OUT / "fig_metacommunity_rescue.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
print("rescue thresholds (smallest d with persistence>=0.95):", thresholds)
# topology summary at pdist=0.1
print("occupancy at pdist=0.1:")
for d in DS2:
    row = {t: (g('H1',16,d,'complete',0.1,'occ') if t=='complete' else g('H2',16,d,t,0.1,'occ'))
           for t in ['complete','ring','random','star']}
    print(f"  d={d}: " + ", ".join(f"{t}={row[t]:.2f}" for t in row))
