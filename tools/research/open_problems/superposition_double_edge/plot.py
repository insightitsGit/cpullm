"""Figures for the superposition double-edge finding (Okabe-Ito, CVD-safe)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
BLUE, VERM, GREEN = "#0072B2", "#D55E00", "#009E73"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150})


def norm01(a):
    a = np.asarray(a, float)
    return (a - a.min()) / (a.ptp() + 1e-12)


def main():
    d = json.loads((OUT / "SWEEP.json").read_text())
    an = json.loads((OUT / "ANALYSIS.json").read_text())
    runs = d["runs"]
    S = np.array([r["sparsity"] for r in runs])
    interf = np.array([r["interference"] for r in runs])
    abrupt = np.array([r["abruptness"] for r in runs])
    vuln = np.array([r["vulnerability"] for r in runs])
    sp = sorted(set(S.tolist()))

    def band(metric):
        m = np.array([np.mean(metric[S == s]) for s in sp])
        e = np.array([np.std(metric[S == s]) for s in sp])
        return m, e

    # ---- Figure A: the three quantities co-move with sparsity ----
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    for metric, c, lab in [(interf, GREEN, "superposition (interference)"),
                           (abrupt, BLUE, "training abruptness"),
                           (vuln, VERM, "adversarial vulnerability")]:
        m, e = band(metric)
        mn, mx = m.min(), m.max()
        mnorm = (m - mn) / (mx - mn + 1e-12)
        enorm = e / (mx - mn + 1e-12)
        ax.plot(sp, mnorm, "-o", color=c, label=lab, lw=2, ms=5)
        ax.fill_between(sp, mnorm - enorm, mnorm + enorm, color=c, alpha=0.15)
    ax.set_xlabel("feature sparsity  S  (P[feature = 0])")
    ax.set_ylabel("normalized value  (min–max)")
    ax.set_title("One knob, three effects: sparsity jointly raises superposition,\n"
                 "training abruptness, and adversarial vulnerability")
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    ax.margins(x=0.02)
    fig.tight_layout()
    fig.savefig(OUT / "fig_comovement.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Figure B: mediation ----
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(10.2, 4.4),
                                   gridspec_kw={"width_ratios": [1.5, 1]})
    sc = axL.scatter(abrupt, vuln, c=interf, cmap="viridis", s=55,
                     edgecolor="k", linewidth=0.4)
    cb = fig.colorbar(sc, ax=axL); cb.set_label("superposition (interference)")
    r_av = an["mediation"]["r_abruptness_vulnerability"]
    pr = an["mediation"]["partial_given_interference"]
    axL.set_xlabel("training abruptness")
    axL.set_ylabel("adversarial vulnerability")
    axL.set_title(f"Vulnerability vs abruptness\nraw r = {r_av:+.2f}   (color = the mediator)")

    bars = [abs(r_av), abs(pr)]
    labels = ["raw\nr(abrupt, vuln)", "partial r\n| superposition"]
    cols = [BLUE, "#999999"]
    axR.bar([0, 1], bars, color=cols, width=0.6)
    for i, b in enumerate(bars):
        axR.text(i, b + 0.02, f"{b:.2f}", ha="center", fontsize=11)
    axR.set_xticks([0, 1]); axR.set_xticklabels(labels, fontsize=9.5)
    axR.set_ylabel("|Pearson r|")
    axR.set_ylim(0, 1)
    axR.set_title("Mediation:\nassociation collapses when\nsuperposition is controlled")
    fig.tight_layout()
    fig.savefig(OUT / "fig_mediation.png", bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / "fig_comovement.png", "and", OUT / "fig_mediation.png")


if __name__ == "__main__":
    main()
