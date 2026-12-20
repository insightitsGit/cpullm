"""Figure: (A) cure rate vs escape rate for the three protocols (escape erodes everything);
(B) decomposition of the CS-cycling advantage into CS-independent steering (real) vs
CS-specific (small, not distinguishable from 0). Okabe-Ito."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "amr_collateral_sensitivity"
D = json.load(open(OUT / "CS.json"))
A = json.load(open(OUT / "CS_ANALYSIS.json"))
res = D["results"]; PS = D["meta"]["ps"]; MUS = D["meta"]["mu_esc"]
BLUE, VERM, GREEN, ORANGE, GREY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999"


def cure(proto, p, mu):
    for r in res:
        if r["p"] == p and r["mu_esc"] == mu:
            return r[proto]["cure_rate"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))

# Panel A: cure vs escape rate, per protocol (at p=1 = best case for CS)
x = np.arange(len(MUS))
for proto, col, mk, lab in [("mono", GREY, "s", "monotherapy"),
                            ("random", BLUE, "o", "random cycling"),
                            ("cs", VERM, "D", "CS-informed cycling")]:
    ax1.plot(x, [cure(proto, 1.0, mu) for mu in MUS], marker=mk, color=col, lw=2.2, ms=7, label=lab)
ax1.set_xticks(x); ax1.set_xticklabels([f"{mu:.0e}" for mu in MUS])
ax1.set_xlabel("escape mutation rate  (generalist resistance)")
ax1.set_ylabel("cure probability")
ax1.set_title("A. Escape evolution erodes every strategy\n(CS repeatability p = 1, best case)")
ax1.legend(frameon=False, fontsize=9); ax1.grid(alpha=0.25); ax1.set_ylim(-0.03, 0.9)
ax1.annotate("escape 'offsets' CS\n(all protocols fail)", xy=(2.5, 0.02), xytext=(2.0, 0.35),
             fontsize=8.5, color="#555", ha="center",
             arrowprops=dict(arrowstyle="->", color="#999"))

# Panel B: decomposition at the informative escape rate (lowest mu)
mu0 = MUS[0]
dec = A["decomposition"][f"mu={mu0:.0e}"]
labels = ["resistance\nsteering\n(CS-independent)", "collateral-sensitivity\nspecific\n(needs repeatability)"]
vals = [dec["steering"], dec["cs_specific"]]
cis = [dec["steering_ci"], dec["cs_specific_ci"]]
cols = [GREEN, ORANGE]
xb = np.arange(2)
for i, (v, ci, c) in enumerate(zip(vals, cis, cols)):
    ax2.bar(i, v, color=c, width=0.55)
    ax2.errorbar(i, v, yerr=[[v - ci[0]], [ci[1] - v]], color="#222", capsize=5, lw=1.5)
ax2.axhline(0, color="#444", lw=1.2, ls="--")
ax2.set_xticks(xb); ax2.set_xticklabels(labels, fontsize=9)
ax2.set_ylabel("gain in cure probability vs random cycling")
ax2.set_title("B. The advantage is mostly CS-INDEPENDENT steering\n"
              "(CS-specific part overlaps 0; flat vs collateral-kill strength)")
for i, (v, ci) in enumerate(zip(vals, cis)):
    sig = "CI excludes 0" if (ci[0] > 0 or ci[1] < 0) else "CI includes 0"
    ax2.text(i, ci[1] + 0.012, f"{v:+.2f}\n[{ci[0]:+.2f},{ci[1]:+.2f}]\n{sig}",
             ha="center", fontsize=8.3)
ax2.set_ylim(-0.08, 0.30)
# invariance annotation
inv = A["cs_extra_invariance"]
ax2.text(0.5, -0.065, "CS-specific ≈ +0.04 for collateral-kill 1.5→8.0 (redundant with switching)",
         ha="center", fontsize=7.6, color="#777", transform=ax2.get_xaxis_transform() if False else ax2.transData)

fig.suptitle("Discovery #3 — is 'collateral-sensitivity cycling' really about collateral sensitivity? "
             "(minimal evolutionary model, 400 seeds)", fontsize=11.5, y=1.02)
fig.tight_layout()
figp = OUT / "fig_cs_cycling.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
