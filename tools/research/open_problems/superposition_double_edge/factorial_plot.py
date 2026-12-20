"""Figure for the sparsity x width factorial: two kinds of superposition
with opposite efficiency signatures. CVD-safe (viridis sequential + Okabe-Ito)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
BLUE, VERM = "#0072B2", "#D55E00"
plt.rcParams.update({"font.size": 10.5, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})


def grid(cellmeans, field, widths, spars):
    fm = cellmeans[field]
    return np.array([[fm[f"m={m}"][f"S={S}"] for S in spars] for m in widths])


def heat(ax, M, widths, spars, title, cmap, fmt="{:.2f}"):
    im = ax.imshow(M, cmap=cmap, aspect="auto")
    ax.set_xticks(range(len(spars)), [f"{s:g}" for s in spars])
    ax.set_yticks(range(len(widths)), [f"{w}" for w in widths])
    ax.set_xlabel("input sparsity  S  →  more sparse")
    ax.set_ylabel("hidden width  m")
    ax.set_title(title, fontsize=10.5)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M[i, j]
            lum = (v - M.min()) / (np.ptp(M) + 1e-12)
            ax.text(j, i, fmt.format(v), ha="center", va="center",
                    fontsize=8.5, color="white" if lum < 0.55 else "black")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03)


def main():
    an = json.loads((OUT / "FACTORIAL_ANALYSIS.json").read_text())
    cm_ = an["cell_means"]
    widths = an["meta"]["widths"]
    spars = an["meta"]["sparsities"]
    s = an["summary"]

    interf = grid(cm_, "interference", widths, spars)
    t95 = grid(cm_, "t95", widths, spars)

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.2))

    heat(axes[0], interf, widths, spars,
         "Superposition (interference)\nboth knobs raise it", "viridis")
    heat(axes[1], t95, widths, spars,
         "Steps to converge (t95)\nlower = faster", "magma", fmt="{:.0f}")

    # panel 3: the sign flip
    ax = axes[2]
    sp_axis = s["sparsity_axis_interf_t95_spearman"]      # per width
    cap_axis = s["capacity_axis_interf_t95_spearman"]      # per sparsity
    x1 = np.arange(len(sp_axis))
    x2 = np.arange(len(cap_axis)) + len(sp_axis) + 1
    ax.bar(x1, sp_axis, color=BLUE, label="sparsity axis (per width)")
    ax.bar(x2, cap_axis, color=VERM, label="capacity axis (per sparsity)")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylim(-1.05, 1.05)
    ax.set_xticks([x1.mean(), x2.mean()], ["sparsity-\ninduced", "capacity-\ninduced"])
    ax.set_ylabel("Spearman(interference, t95)")
    ax.set_title("Opposite efficiency signatures\nsuperposition → faster vs slower",
                 fontsize=10.5)
    ax.legend(fontsize=8, loc="upper left", frameon=False)
    ax.text(x1.mean(), 0.30, "faster\n(negative)", ha="center", fontsize=8.5, color=BLUE)
    ax.text(x2.mean(), -0.42, "slower\n(positive)", ha="center", fontsize=8.5, color=VERM)

    fig.suptitle("Two kinds of superposition in the toy model: sparsity vs capacity pressure",
                 fontsize=12, y=1.02)
    fig.tight_layout()
    p = OUT / "fig_factorial.png"
    fig.savefig(p, bbox_inches="tight")
    print("wrote", p)


if __name__ == "__main__":
    main()
