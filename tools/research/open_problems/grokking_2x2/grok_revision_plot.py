"""Figure for the grokking revision at the ORIGINAL per-optimizer configs (CVD-safe Okabe-Ito).
Left: grok steps per cell (eval-every-10, 6 seeds) with the misalignment slowdown per optimizer.
Right: 2D weight-norm trajectories (mechanism) -- Muon groks at low norm (~25), AdamW needs ~62-65.
Keeps a censoring arrow only if a cell fails to grok (none do at the original configs)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "grokking_2x2"
BLUE, VERM, GREEN, ORANGE = "#0072B2", "#D55E00", "#009E73", "#E69F00"
MAX_STEPS = 45000
plt.rcParams.update({"font.size": 10.5, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})


def main():
    d = json.loads((OUT / "REVISION.json").read_text())
    an = json.loads((OUT / "REVISION_ANALYSIS.json").read_text())
    runs = d["runs"]
    pc = an["per_cell"]

    cells = [("adamw", 0.5, "AdamW\naligned"), ("adamw", 0.3, "AdamW\nmisaligned"),
             ("muon", 0.5, "Muon\naligned"), ("muon", 0.3, "Muon\nmisaligned")]
    colors = [BLUE, BLUE, VERM, VERM]
    hatch = [None, "//", None, "//"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.6))

    # ---- left: grok steps per cell ----
    ymax = max(pc[f"{o}_frac{f}"]["grok_mean"] or MAX_STEPS for o, f, _ in cells)
    for i, (opt, frac, lab) in enumerate(cells):
        key = f"{opt}_frac{frac}"
        v = pc[key]
        if v["grok_mean"]:
            ax1.bar(i, v["grok_mean"], yerr=v["grok_std"], color=colors[i],
                    hatch=hatch[i], edgecolor="white", capsize=4, width=0.68)
            ax1.text(i, v["grok_mean"] + ymax * 0.03, f"{v['grok_mean']:.0f}", ha="center", fontsize=9)
        else:
            ax1.bar(i, MAX_STEPS, color="none", edgecolor=colors[i], hatch=hatch[i],
                    width=0.68, linewidth=1.3)
            ax1.annotate("", xy=(i, MAX_STEPS * 1.07), xytext=(i, MAX_STEPS * 0.95),
                         arrowprops=dict(arrowstyle="-|>", color=colors[i], lw=2))
            ax1.text(i, MAX_STEPS * 0.5, f"never groks\n(0/{v['n']})", ha="center",
                     va="center", fontsize=8.5, color=colors[i], fontweight="bold")
    # slowdown ratio brackets per optimizer
    sl = an["misalignment_slowdown"]
    for grp, x0, x1 in [("adamw", 0, 1), ("muon", 2, 3)]:
        r = sl[grp].get("slowdown_ratio")
        if r:
            ax1.text((x0 + x1) / 2, ymax * 1.12, f"{r:.1f}× slowdown", ha="center",
                     fontsize=9, color=colors[x0], fontweight="bold")
    ax1.set_xticks(range(4), [c[2] for c in cells])
    ax1.set_ylabel("steps to grok (val acc ≥ 0.9)")
    ax1.set_ylim(0, ymax * 1.22)
    ax1.set_title("Grokking onset (original configs, eval-every-10, 6 seeds)\n"
                  "Muon ~4× vs AdamW ~12× misalignment slowdown", fontsize=10.5)

    # ---- right: weight-norm trajectories (seed 0 per cell) ----
    for (opt, frac, lab), c, h in zip(cells, colors, ["-", "--", "-", "--"]):
        r = next(x for x in runs if x["opt"] == opt and x["frac"] == frac and x["seed"] == 0)
        tr = np.array(r["norm_traj"])        # (step, norm)
        ax2.plot(tr[:, 0], tr[:, 1], h, color=c, lw=1.8,
                 label=lab.replace("\n", " "))
        if r["grok_step"]:
            ax2.scatter([r["grok_step"]], [r["norm_at_grok"]], color=c, s=45, zorder=5,
                        edgecolor="white", linewidth=1)
    ax2.set_xlabel("training step")
    ax2.set_ylabel("2D weight norm  ‖fc1,fc2‖_F")
    ax2.set_title("Mechanism: Muon groks at low norm (~25),\nAdamW must grow to ~62–65 "
                  "(dots = grok onset)", fontsize=10.5)
    ax2.legend(fontsize=8.5, frameon=False, loc="center right")
    # zoom x to where the action is (AdamW misaligned groks ~18k)
    xmax = max((r["grok_step"] or 0) for r in runs) * 1.15
    ax2.set_xlim(0, xmax)

    fig.suptitle("Muon × misalignment grokking, re-run at original configs with finer evaluation",
                 fontsize=12, y=1.02)
    fig.tight_layout()
    p = OUT / "fig_grok_revision.png"
    fig.savefig(p, bbox_inches="tight")
    print("wrote", p)


if __name__ == "__main__":
    main()
