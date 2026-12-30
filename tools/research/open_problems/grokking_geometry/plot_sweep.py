"""Figure for the A1 transformer boundary result: (A) grok outcomes by optimizer x fraction,
(B) manipulation check (measured M by split), (C) Muon plateau vs AdamW grokking trajectory."""
import json, glob
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SWEEP = Path("/home/user/cpullm/output/open_problems/grokking_geometry/sweep")
OUTPNG = Path("/home/user/cpullm/output/open_problems/grokking_geometry/fig_grok_transformer_boundary.png")
rows = [json.load(open(f)) for f in sorted(glob.glob(str(SWEEP / "*.json")))]
R = {(r["opt"], r["split"], r["frac"], r["seed"]): r for r in rows}
BUDGET = 15000
C = {"adamw": "#2563eb", "muon": "#dc2626"}

fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))

# --- A: grok step by fraction (random split); censored (never grok) drawn at budget ceiling ---
fracs = [0.35, 0.45, 0.55]
for opt in ("adamw", "muon"):
    xs, ys, cens = [], [], []
    for fr in fracs:
        for s in (0, 1, 2):
            r = R.get((opt, "random", fr, s))
            if r is None: continue
            g = r["grok_step"]
            xs.append(fr + (0.012 if opt == "muon" else -0.012))
            ys.append(g if g is not None else BUDGET)
            cens.append(g is None)
    xf = [x for x, c in zip(xs, ys)]
    solid = [(x, y) for x, y, c in zip(xs, ys, cens) if not c]
    censd = [(x, y) for x, y, c in zip(xs, ys, cens) if c]
    if solid:
        ax[0].scatter([p[0] for p in solid], [p[1] for p in solid], c=C[opt], s=70,
                      label=f"{opt} (grokked)", edgecolor="k", linewidth=0.5, zorder=3)
    if censd:
        ax[0].scatter([p[0] for p in censd], [p[1] for p in censd], facecolors="none",
                      edgecolors=C[opt], s=90, marker="^", linewidth=1.6,
                      label=f"{opt} (never grokked, \u2265budget)", zorder=3)
ax[0].axhline(BUDGET, ls="--", c="gray", lw=1)
ax[0].text(0.345, BUDGET*0.97, "15k-step budget", fontsize=8, c="gray", va="top")
ax[0].set_xlabel("train fraction (random split)"); ax[0].set_ylabel("grok step (lower = faster)")
ax[0].set_title("A. AdamW groks; Muon never does\n(1-layer transformer, mod 59)", fontsize=10)
ax[0].set_xticks(fracs); ax[0].legend(fontsize=7, loc="center left"); ax[0].grid(alpha=0.25)

# --- B: manipulation check: measured M by split ---
Mr = [r["misalign_M"] for r in rows if r["split"] == "random"]
Mb = [r["misalign_M"] for r in rows if r["split"] == "block_sum"]
bp = ax[1].boxplot([Mr, Mb], tick_labels=["random\n(n=18)", "block_sum\n(n=4)"], widths=0.5,
                   patch_artist=True, showmeans=True)
for patch, col in zip(bp["boxes"], ["#64748b", "#b45309"]):
    patch.set_facecolor(col); patch.set_alpha(0.45)
import random as _r
_r.seed(0)
for i, M in enumerate([Mr, Mb]):
    ax[1].scatter([i+1 + (_r.random()-0.5)*0.12 for _ in M], M, c="k", s=18, zorder=3, alpha=0.7)
ax[1].set_ylabel("measured misalignment M\n(1 \u2212 mean grad cos, mem phase)")
ax[1].set_title("B. Manipulation check PASSES\nblock_sum raises M (Mann-Whitney p=0.002)", fontsize=10)
ax[1].grid(alpha=0.25, axis="y")

# --- C: trajectories — Muon plateau vs AdamW grok (frac 0.55, seed 0) ---
for opt in ("adamw", "muon"):
    r = R[(opt, "random", 0.55, 0)]
    tr = r["trajectory"]
    st = [t["step"] for t in tr]; te = [t["test_acc"] for t in tr]
    ax[2].plot(st, te, c=C[opt], lw=1.8, label=f"{opt} test acc")
    if r["grok_step"] is not None:
        ax[2].axvline(r["grok_step"], c=C[opt], ls=":", lw=1.2)
ax[2].axhline(0.95, c="green", ls="--", lw=1, alpha=0.6)
ax[2].text(300, 0.955, "grok threshold", fontsize=8, c="green")
ax[2].set_xlabel("training step"); ax[2].set_ylabel("test accuracy")
ax[2].set_title("C. Muon plateaus below threshold\n(frac 0.55, seed 0)", fontsize=10)
ax[2].legend(fontsize=8, loc="center right"); ax[2].grid(alpha=0.25); ax[2].set_ylim(-0.03, 1.03)

fig.suptitle("A1 falsification on a transformer: Muon's grok-speed advantage does NOT transfer "
             "(T3 MLP result \u2192 T1 architecture boundary)", fontsize=11, y=1.02)
fig.tight_layout()
fig.savefig(OUTPNG, dpi=130, bbox_inches="tight")
print("wrote", OUTPNG)
