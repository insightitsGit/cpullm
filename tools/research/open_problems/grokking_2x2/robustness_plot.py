"""Robustness figure: misalignment-slowdown ratio R by condition, coloured by optimizer.
Shows the clean non-overlap -- AdamW R >= 6.5x everywhere, Muon R <= 4x everywhere --
across weight decays and moduli, including matched wd=0.5. Okabe-Ito CVD-safe pair.
"""
from __future__ import annotations
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[4] / "output" / "open_problems" / "grokking_2x2"
COL = {"adamw": "#0072B2", "muon": "#D55E00"}
INK = "#1a1a1a"

LABEL = {
    "adamw|p71|wd0.5": "AdamW · p71 · wd 0.5  (matched)",
    "adamw|p71|wd1.0": "AdamW · p71 · wd 1.0",
    "adamw|p71|wd2.0": "AdamW · p71 · wd 2.0",
    "adamw|p97|wd2.0": "AdamW · p97 · wd 2.0",
    "muon|p71|wd0.5": "Muon · p71 · wd 0.5",
    "muon|p97|wd0.5": "Muon · p97 · wd 0.5",
}
ORDER = ["adamw|p71|wd2.0", "adamw|p97|wd2.0", "adamw|p71|wd1.0", "adamw|p71|wd0.5",
         "muon|p71|wd0.5", "muon|p97|wd0.5"]


def main():
    d = json.loads((OUT / "ROBUSTNESS.json").read_text())
    rows = [(k, d[k]["misalignment_ratio"]) for k in ORDER if k in d]
    ys = list(range(len(rows)))[::-1]
    fig, ax = plt.subplots(figsize=(6.6, 3.9), dpi=200)
    ax.set_facecolor("white"); fig.patch.set_facecolor("white")
    # separation band between the two optimizer clusters (between 4.0 and 6.5)
    ax.axvspan(4.0, 6.5, color="#f0f1f3", zorder=0)
    ax.annotate("gap — no overlap", (5.25, len(rows) - 0.5), ha="center", va="center",
                fontsize=7.5, color="#888", rotation=90)
    for y, (k, r) in zip(ys, rows):
        opt = "adamw" if k.startswith("adamw") else "muon"
        ax.plot([0, r], [y, y], color=COL[opt], lw=2.0, zorder=2, solid_capstyle="round")
        ax.plot(r, y, "o", color=COL[opt], ms=9, zorder=3)
        ax.annotate(f"{r:.1f}\u00d7", (r, y), xytext=(7, 0), textcoords="offset points",
                    va="center", ha="left", fontsize=9, color=INK)
        ax.annotate(LABEL[k], (0, y), xytext=(2, 10), textcoords="offset points",
                    va="bottom", ha="left", fontsize=8.2, color=INK)
    ax.set_yticks([])
    ax.set_ylim(-0.6, len(rows) + 0.1)
    ax.set_xlim(0, 13.5)
    ax.set_xlabel("Misalignment slowdown  R = steps(frac 0.3) / steps(frac 0.5)", fontsize=9.5)
    ax.set_title("Muon is more robust to misalignment than AdamW — across wd and modulus",
                 fontsize=11, fontweight="bold", color=INK, pad=8)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="x", color="#e6e8eb", lw=0.7, zorder=0)
    ax.tick_params(colors=INK)
    # legend via text swatches
    ax.annotate("AdamW", (12.6, 0.4), color=COL["adamw"], fontsize=9, fontweight="bold", ha="right")
    ax.annotate("Muon", (12.6, -0.1), color=COL["muon"], fontsize=9, fontweight="bold", ha="right")
    fig.tight_layout()
    out = OUT / "robustness.png"
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    print("wrote", out)


if __name__ == "__main__":
    main()
