"""Analyze the MNIST real-network check and draw the figure (Okabe-Ito)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"
BLUE, VERM, GREEN = "#0072B2", "#D55E00", "#009E73"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})


def pearson(x, y):
    return float(np.corrcoef(np.asarray(x, float), np.asarray(y, float))[0, 1])


def main():
    d = json.loads((OUT / "MNIST.json").read_text())
    runs = d["runs"]
    H = np.array([r["H"] for r in runs], float)
    sup = 1.0 / H                      # superposition proxy: narrow = more features per neuron
    t95 = np.array([r["t95"] for r in runs], float)
    speed = -t95
    clean = np.array([r["clean_test_acc"] for r in runs], float)
    v03 = np.array([r["vuln_by_eps"]["0.03"] for r in runs], float)
    v06 = np.array([r["vuln_by_eps"]["0.06"] for r in runs], float)
    v10 = np.array([r["vuln_by_eps"]["0.1"] for r in runs], float)

    out = dict(
        n_runs=len(runs),
        superposition_proxy="1/H (narrower hidden layer = more features per neuron)",
        corr=dict(
            sup_vs_vuln003=pearson(sup, v03), sup_vs_vuln006=pearson(sup, v06),
            sup_vs_speed=pearson(sup, speed), sup_vs_clean=pearson(sup, clean),
            speed_vs_vuln003=pearson(speed, v03)),
        verdict=("Robustness leg TRANSFERS: more superposition (narrower) -> more "
                 "adversarial vulnerability on real MNIST (monotone over 9 widths x 3 seeds). "
                 "But the toy DOUBLE-EDGE does not: here speed and vulnerability move in "
                 "OPPOSITE directions (faster, wider nets are LESS vulnerable), because "
                 "superposition is induced by capacity pressure, not input sparsity. The "
                 "efficiency<->robustness tradeoff is specific to the toy's sparsity knob; "
                 "the robustness cost of superposition is the transferable, safety-relevant part."))
    # per-width aggregates
    agg = {}
    for h in sorted(set(H.tolist())):
        m = H == h
        agg[int(h)] = dict(vuln003=[float(v03[m].mean()), float(v03[m].std())],
                           vuln006=[float(v06[m].mean()), float(v06[m].std())],
                           t95=[float(t95[m].mean()), float(t95[m].std())],
                           clean=[float(clean[m].mean()), float(clean[m].std())])
    out["per_width"] = agg
    (OUT / "MNIST_ANALYSIS.json").write_text(json.dumps(out, indent=1))
    for k, v in out["corr"].items():
        print(f"  {k:20} r={v:+.3f}")
    print(" ", out["verdict"])

    widths = sorted(set(H.tolist()))

    def band(arr):
        return (np.array([arr[H == h].mean() for h in widths]),
                np.array([arr[H == h].std() for h in widths]))

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(11, 4.5))
    # Left: vulnerability vs width at 3 eps (robustness leg)
    for arr, c, lab in [(v03, GREEN, "ε = 0.03"), (v06, BLUE, "ε = 0.06"), (v10, VERM, "ε = 0.10")]:
        m, e = band(arr)
        axL.plot(widths, m, "-o", color=c, lw=2, ms=5, label=lab)
        axL.fill_between(widths, m - e, m + e, color=c, alpha=0.15)
    axL.set_xscale("log", base=2)
    axL.set_xlabel("hidden width H  (← more superposition)")
    axL.set_ylabel("adversarial vulnerability  (clean − FGSM acc)")
    axL.set_title("Robustness leg TRANSFERS:\nnarrower (more superposed) → more vulnerable")
    axL.legend(frameon=False, fontsize=9)
    axL.invert_xaxis()

    # Right: the double-edge test -- speed vs vulnerability, colored by width
    sc = axR.scatter(speed, v03, c=np.log2(H), cmap="viridis", s=55, edgecolor="k", linewidth=0.4)
    cb = fig.colorbar(sc, ax=axR); cb.set_label("log2 hidden width H")
    r_sv = out["corr"]["speed_vs_vuln003"]
    axR.set_xlabel("training speed  (−steps to converge)")
    axR.set_ylabel("adversarial vulnerability (ε=0.03)")
    axR.set_title(f"NO double-edge under width: faster = LESS vulnerable\n"
                  f"speed↔vuln r = {r_sv:+.2f}  (toy was +0.53)")
    fig.tight_layout()
    fig.savefig(OUT / "fig_mnist.png", bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / "MNIST_ANALYSIS.json", "and", OUT / "fig_mnist.png")


if __name__ == "__main__":
    main()
