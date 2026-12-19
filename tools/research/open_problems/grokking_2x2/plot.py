"""Interaction figure for the 2x2 grokking result. Reads the per-run JSONs, computes
cell mean/SD of grok_step, and draws an interaction plot (log y). Non-parallel lines
= the optimizer x misalignment interaction the engine hypothesised.

Palette: Okabe-Ito CVD-safe pair (#0072B2 blue = AdamW, #D55E00 vermillion = Muon).
Static image for the preprint: one mode, no hover; axis + direct labels stand in for a table.
"""
from __future__ import annotations
import json
from pathlib import Path
from statistics import mean, pstdev
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[4] / "output" / "open_problems" / "grokking_2x2"
FRACS = [0.3, 0.5]            # 0.3 = misaligned (strong grokking), 0.5 = more aligned
OPTS = ["adamw", "muon"]
COL = {"adamw": "#0072B2", "muon": "#D55E00"}
LAB = {"adamw": "AdamW", "muon": "Muon"}
INK = "#1a1a1a"


def cell_stats(opt, frac):
    vals = []
    for f in OUT.glob(f"run_{opt}_f{frac}_s*.json"):
        vals.append(json.loads(f.read_text())["grok_step"])
    return mean(vals), (pstdev(vals) if len(vals) > 1 else 0.0), len(vals)


def main():
    stats = {(o, f): cell_stats(o, f) for o in OPTS for f in FRACS}
    xpos = {0.3: 0, 0.5: 1}
    fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=200)
    ax.set_facecolor("white"); fig.patch.set_facecolor("white")

    for o in OPTS:
        ys = [stats[(o, f)][0] for f in FRACS]
        es = [stats[(o, f)][1] for f in FRACS]
        xs = [xpos[f] for f in FRACS]
        ax.errorbar(xs, ys, yerr=es, color=COL[o], lw=2.2, marker="o", ms=8,
                    capsize=4, elinewidth=1.4, zorder=3, clip_on=False)
        # direct series label at the left end (misaligned side)
        ax.annotate(LAB[o], (xs[0], ys[0]), textcoords="offset points", xytext=(-10, 8),
                    ha="right", va="bottom", color=COL[o], fontsize=12, fontweight="bold")
        for x, y in zip(xs, ys):
            ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points", xytext=(8, -4),
                        ha="left", va="top", color=INK, fontsize=9)

    ax.set_yscale("log")
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Misaligned\n(train frac 0.3)", "More aligned\n(train frac 0.5)"], fontsize=10)
    ax.set_xlim(-0.35, 1.25)
    ax.set_ylabel("Steps to grokking  (val acc \u2265 0.9, log scale)", fontsize=10.5)
    ax.set_title("Muon \u00d7 low-loss-region misalignment interaction on grokking",
                 fontsize=12, fontweight="bold", color=INK, pad=10)
    # speedup annotations
    s_hi = stats[("adamw", 0.3)][0] / stats[("muon", 0.3)][0]
    s_lo = stats[("adamw", 0.5)][0] / stats[("muon", 0.5)][0]
    ax.annotate(f"Muon speedup {s_hi:.1f}\u00d7", (0, (stats[('adamw',0.3)][0]*stats[('muon',0.3)][0])**0.5),
                ha="center", fontsize=9, color="#555", rotation=90, va="center")
    ax.annotate(f"{s_lo:.1f}\u00d7", (1, (stats[('adamw',0.5)][0]*stats[('muon',0.5)][0])**0.5),
                ha="center", fontsize=9, color="#555", rotation=90, va="center")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#e6e8eb", lw=0.8, zorder=0)
    ax.tick_params(colors=INK)
    cap = ("Non-parallel lines = interaction. Muon's grokking speedup is far larger under high "
           "misalignment\n(6.3\u00d7) than when train/val regions are more aligned (2.3\u00d7). "
           "Modular addition mod 71, MLP, 3 seeds; bars = SD.")
    fig.text(0.5, -0.02, cap, ha="center", va="top", fontsize=7.6, color="#555", wrap=True)
    fig.tight_layout()
    out = OUT / "interaction.png"
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    print("wrote", out)
    # also print the numbers used
    for k, v in stats.items():
        print(k, "mean=%.0f sd=%.0f n=%d" % v)


if __name__ == "__main__":
    main()
