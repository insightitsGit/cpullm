"""Figure: the RL reasoning debate is one phase diagram. A: sharpening regime -- RL wins pass@1, the
base overtakes at high k (a crossover). B: expansion regime -- RL dominates at every k. C: the critical
expansion eps*(D) boundary (closed form vs simulation) separating the two, with the crossover budget k*
that explodes as diversity collapse weakens."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "rl_reasoning"
R = json.load(open(OUT / "PASSK.json"))
A = json.load(open(OUT / "PASSK_ANALYSIS.json"))
cells, curves, meta = R["cells"], R["curves"], R["meta"]
kgrid = np.array(meta["kgrid"]); DIV = meta["div"]; EPS = meta["eps"]
BLUE, VERM, GREEN, ORANGE, GREY, PURPLE = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999", "#CC79A7"

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.6, 4.5))


def plot_curves(ax, key, title):
    c = curves[key]
    base = np.array(c["base"]); rl = np.array(c["rl"])
    ax.plot(kgrid, base, "-", color=GREY, lw=2.4, label="base model")
    ax.plot(kgrid, rl, "-", color=VERM, lw=2.4, label="RL model")
    ax.set_xscale("log")
    ax.set_xlabel("k  (samples per problem, pass@k)")
    ax.set_ylabel("coverage  (pass@k)")
    ax.set_title(title)
    ax.grid(alpha=0.25); ax.legend(frameon=False, fontsize=9, loc="lower right")
    return base, rl


# Panel A: sharpening regime (D=4, eps=0) -- crossover
base, rl = plot_curves(ax1, "eps=0.0|D=4", "A. Sharpening regime (little new reach)\nRL wins pass@1, base overtakes at high k")
gap = rl - base
xi = np.where(np.diff(np.sign(gap)))[0]
if len(xi):
    kc = kgrid[xi[0] + 1]
    ax1.axvline(kc, color=BLUE, ls="--", lw=1.4)
    ax1.annotate(f"crossover\nk* ≈ {kc:,}", xy=(kc, base[xi[0] + 1]), xytext=(kc * 1.4, 0.18),
                 fontsize=8, color=BLUE)
ax1.annotate("RL ahead\nat pass@1", xy=(1, rl[0]), xytext=(1.3, rl[0] + 0.03), fontsize=8, color=VERM)

# Panel B: expansion regime (D=16, eps=0.1) -- no crossover
plot_curves(ax2, "eps=0.1|D=16", "B. Expansion regime (real new reach)\nRL dominates at every k — no crossover")
ax2.annotate("RL stays ahead\n(new problems the\nbase never solves)", xy=(1e3, 0.45), xytext=(20, 0.30),
             fontsize=8, color=VERM)

# Panel C: phase boundary eps*(D) + k* scaling
crit = A["critical_expansion"]
Ds = np.array(DIV, float)
estar = np.array([crit[str(D)]["eps_star_closed_form"] for D in DIV])
estar_i = np.array([crit[str(D)]["eps_star_interp"] for D in DIV])
ax3.plot(Ds, estar, "-", color=BLUE, lw=2.4, label="ε*(D) closed form  = 1/m(D) − 1")
ax3.plot(Ds, estar_i, "o", color=VERM, ms=8, label="ε*(D) simulation")
ax3.set_xscale("log"); ax3.set_yscale("log")
ax3.set_xlabel("diversity ceiling  D  (distinct solutions RL can emit)")
ax3.set_ylabel("critical fresh-reach  ε*")
ax3.set_title("C. One phase boundary reconciles the camps:\nexpansion needs ε > ε*(D)")
ax3.grid(alpha=0.25, which="both")
ax3.fill_between(Ds, estar, 1.0, color=GREEN, alpha=0.08)
ax3.fill_between(Ds, 1e-3, estar, color=VERM, alpha=0.08)
ax3.text(5, 0.33, "EXPANSION\n(RL wins at k→∞)", fontsize=8, color=GREEN)
ax3.text(20, 0.0016, "SHARPENING\n(base wins at k→∞)", fontsize=8, color=VERM)
# annotate k* (budget to SEE the crossover) along the sharpening boundary
kstar = A["kstar_eps0"]
for D in DIV:
    ks = kstar[str(D)]
    ax3.annotate(f"k*≈{ks:,.0f}", xy=(D, crit[str(D)]["eps_star_closed_form"]),
                 xytext=(D * 0.75, crit[str(D)]["eps_star_closed_form"] * 0.33), fontsize=7, color=GREY)
ax3.legend(frameon=False, fontsize=8, loc="upper right")
ax3.set_ylim(1e-3, 1.0)

fig.suptitle("Does RL expand reasoning or only sharpen it? Both — set by exploration reach ε vs the "
             "diversity ceiling D", fontsize=12.0, y=1.02)
fig.tight_layout()
fig.savefig(OUT / "fig_passk.png", dpi=150, bbox_inches="tight")
print("wrote fig_passk.png")
