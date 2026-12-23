"""Hardening figure for Discovery #6. A: finite-sample pass@k -- the crossover is visible only when the
sample budget n reaches k* (D=4) and invisible otherwise (D=64). B: the closed-form boundary
eps*(D,Q0) holds across difficulty laws and base reach. C: the base-catches-up crossover needs a hard
dead-zone atom (mode collapse), not mere correlation."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "rl_reasoning"
H = json.load(open(OUT / "PASSK_HARDEN.json"))
BLUE, VERM, GREEN, ORANGE, GREY, PURPLE = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999", "#CC79A7"

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.6, 4.5))

# Panel A: H1 finite-sample measurement, n=1024, D=4 (crossover) vs D=64 (none)
for D, cross_col, lab in [(4, BLUE, "D = 4 (strong collapse)"), (64, ORANGE, "D = 64 (mild collapse)")]:
    c = H["H1_finite_sample"][f"D={D}|n=1024"]
    kg = np.array(c["kgrid"]); base = np.array(c["base"]); rl = np.array(c["rl"])
    ax1.plot(kg, base, "-", color=GREY, lw=1.6, alpha=0.9)
    ax1.plot(kg, rl, "-", color=cross_col, lw=2.3, label=lab)
    if c["cross_within_budget"] > 0:
        ax1.axvline(c["cross_within_budget"], color=cross_col, ls="--", lw=1.2)
ax1.plot([], [], "-", color=GREY, lw=1.6, label="base model (both)")
ax1.set_xscale("log")
ax1.set_xlabel("k  (pass@k, measured with n = 1024 samples)")
ax1.set_ylabel("coverage  (unbiased pass@k)")
ax1.set_title("A. Finite-sample measurement: the crossover\nis visible only when k* ≤ budget n")
ax1.legend(frameon=False, fontsize=8, loc="lower right"); ax1.grid(alpha=0.25)
ax1.annotate("D=4 crossover\nseen at k≈220", xy=(220, 0.40), xytext=(2, 0.44), fontsize=7.5, color=BLUE)
ax1.annotate("D=64: RL stays ahead\n(k*≈10⁶, off-budget →\nlooks like expansion)", xy=(1024, 0.47),
             xytext=(10, 0.60), fontsize=7.5, color=ORANGE)

# Panel B: H2 closed-form vs simulated boundary across difficulty laws & Q0
kinds = {"beta": BLUE, "loguniform": GREEN, "powerlaw": VERM}
for key, row in H["H2_difficulty_Q0"].items():
    kind = key.split("|")[0]
    cf, sim = row["eps_star_closed"], row["eps_star_sim"]
    if np.isfinite(cf) and np.isfinite(sim) and cf > 0:
        ax2.scatter(cf, sim, s=34, color=kinds[kind], alpha=0.75, edgecolor="none")
lims = [8e-4, 1.0]
ax2.plot(lims, lims, "--", color=GREY, lw=1.3, label="y = x (exact)")
for kind, col in kinds.items():
    ax2.scatter([], [], color=col, label=kind)
ax2.set_xscale("log"); ax2.set_yscale("log"); ax2.set_xlim(lims); ax2.set_ylim(lims)
ax2.set_xlabel("ε*  closed form  = Q0(1−m)/(m(1−Q0))")
ax2.set_ylabel("ε*  from simulation")
ax2.set_title("B. The phase boundary is universal:\nholds across difficulty laws and base reach")
ax2.legend(frameon=False, fontsize=8, loc="upper left"); ax2.grid(alpha=0.25, which="both")
ax2.text(0.5, 1.4e-3, "27 cells (3 laws × 3 Q0 × 3 D)\nmax rel. err 1e-12", fontsize=7.5, color=GREY)

# Panel C: H3 -- gap(k) = RL - base; overdispersion (no cross) vs zero-inflation (cross appears)
od = H["H3_correlation"]["overdispersion"]["kappa=4"]
kg = np.array(od["kgrid"])
ax3.plot(kg, np.array(od["rl"]) - np.array(od["base"]), "--", color=GREY, lw=1.8,
         label="overdispersion κ=4 (no dead zone)")
for pi, col in [("pi=0.0", BLUE), ("pi=0.1", ORANGE), ("pi=0.3", VERM)]:
    c = H["H3_correlation"]["zero_inflation"][pi]
    kg = np.array(c["kgrid"]); gap = np.array(c["rl"]) - np.array(c["base"])
    ax3.plot(kg, gap, "-", color=col, lw=2.2, label=f"dead-zone {pi.replace('pi=','π=')}")
ax3.axhline(0, color="#333", lw=1.0)
ax3.set_xscale("log")
ax3.set_xlabel("k  (pass@k)")
ax3.set_ylabel("RL − base coverage gap")
ax3.set_title("C. The crossover needs a dead-zone atom\n(mode collapse), not mere correlation")
ax3.legend(frameon=False, fontsize=8, loc="upper right"); ax3.grid(alpha=0.25)
ax3.annotate("gap < 0 ⇒ base wins\n(only with a dead zone)", xy=(1e4, -0.05), xytext=(30, -0.14),
             fontsize=7.5, color=VERM)

fig.suptitle("Hardening Discovery #6: the sharpening-vs-expansion phase boundary survives finite-sample "
             "measurement, difficulty laws, and mechanism", fontsize=11.5, y=1.02)
fig.tight_layout()
fig.savefig(OUT / "fig_passk_harden.png", dpi=150, bbox_inches="tight")
print("wrote fig_passk_harden.png")
