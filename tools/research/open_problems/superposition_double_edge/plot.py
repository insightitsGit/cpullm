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
    vuln = np.array([r["vulnerability"] for r in runs])
    t95 = np.array([r["t95"] for r in runs], float)
    speed = -t95                              # faster training = fewer steps
    alpha = np.array([r["power_law_alpha"] for r in runs], float)
    sp = sorted(set(S.tolist()))

    def band(metric):
        m = np.array([np.mean(metric[S == s]) for s in sp])
        e = np.array([np.std(metric[S == s]) for s in sp])
        return m, e

    # ---- Figure A: superposition, training speed, vulnerability all co-move ----
    fig, ax = plt.subplots(figsize=(7.4, 4.7))
    for metric, c, lab in [(interf, GREEN, "superposition (interference)"),
                           (speed, BLUE, "training speed  (−steps to converge)"),
                           (vuln, VERM, "adversarial vulnerability")]:
        m, e = band(metric)
        mn, mx = m.min(), m.max()
        mnorm = (m - mn) / (mx - mn + 1e-12)
        enorm = e / (mx - mn + 1e-12)
        ax.plot(sp, mnorm, "-o", color=c, label=lab, lw=2, ms=5)
        ax.fill_between(sp, mnorm - enorm, mnorm + enorm, color=c, alpha=0.15)
    ax.set_xlabel("feature sparsity  S  (P[feature = 0])")
    ax.set_ylabel("normalized value  (min–max)")
    ax.set_title("One knob, two edges: feature sparsity jointly raises superposition,\n"
                 "training speed, AND adversarial vulnerability")
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    ax.margins(x=0.02)
    fig.tight_layout()
    fig.savefig(OUT / "fig_comovement.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Figure B: power-law exponent -> universal ~1 under superposition ----
    fig, ax = plt.subplots(figsize=(7.0, 4.5))
    m, e = band(alpha)
    ax.errorbar(sp, m, yerr=e, fmt="-o", color=BLUE, lw=2, ms=5, capsize=3)
    ax.axhline(1.0, ls="--", color="#888888", lw=1.2)
    ax.text(0.02, 1.03, "universal exponent ≈ 1", color="#555555", fontsize=9)
    ax.set_xlabel("feature sparsity  S")
    ax.set_ylabel("fitted loss power-law exponent  α")
    ax.set_title("Training dynamics become universal under superposition\n"
                 "(α → 1 as sparsity rises; cf. arXiv:2602.01045)")
    fig.tight_layout()
    fig.savefig(OUT / "fig_powerlaw.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Figure C: common cause (both legs depend on superposition) ----
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(10.6, 4.5),
                                   gridspec_kw={"width_ratios": [1.4, 1]})
    sc = axL.scatter(speed, vuln, c=interf, cmap="viridis", s=55,
                     edgecolor="k", linewidth=0.4)
    cb = fig.colorbar(sc, ax=axL); cb.set_label("superposition (interference)")
    axL.set_xlabel("training speed  (−steps to converge)")
    axL.set_ylabel("adversarial vulnerability")
    axL.set_title("Fast + vulnerable sit together (top-right) —\nand both are the high-superposition models (color)")

    sd = an["sparsity_drives"]; sup = an["superposition_drives"]
    pr = abs(an["mediation"]["speed"]["partial_given_interference"])
    names = ["S→superposition", "superp.→speed", "superp.→vulnerability", "speed↔vuln\n| superp. (direct)"]
    vals = [abs(sd["interference"]), abs(sup["t95"]), abs(sup["vulnerability"]), pr]
    cols = [GREEN, BLUE, VERM, "#999999"]
    axR.barh(range(4), vals, color=cols)
    for i, v in enumerate(vals):
        axR.text(v + 0.02, i, f"{v:.2f}", va="center", fontsize=10)
    axR.set_yticks(range(4)); axR.set_yticklabels(names, fontsize=9)
    axR.invert_yaxis(); axR.set_xlim(0, 1); axR.set_xlabel("|Pearson r|")
    axR.set_title("Both legs strong THROUGH superposition;\ndirect speed↔vuln link weak")
    fig.tight_layout()
    fig.savefig(OUT / "fig_commoncause.png", bbox_inches="tight")
    plt.close(fig)
    print("wrote fig_comovement.png, fig_powerlaw.png, fig_commoncause.png")


if __name__ == "__main__":
    main()
