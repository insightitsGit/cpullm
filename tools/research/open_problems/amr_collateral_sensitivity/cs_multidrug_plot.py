"""Hardening figure: CS-vs-steering advantage as a function of cross-resistance chi, one line
per drug count D. Shows the boundary: flat at 0 for D=2 and at chi=0; rises where >=3 drugs AND
cross-resistance coincide. Okabe-Ito."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "amr_collateral_sensitivity"
A = json.load(open(OUT / "CS_MULTIDRUG_ANALYSIS.json"))["grid"]
D = json.load(open(OUT / "CS_MULTIDRUG.json"))
DS = D["meta"]["Ds"]; CHIS = D["meta"]["chis"]
BLUE, VERM, GREEN, GREY = "#0072B2", "#D55E00", "#009E73", "#999999"
colmap = {2: GREY, 3: BLUE, 4: VERM}

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))

# Panel A: cs - steer vs chi, per D, with CI bands
for Dn in DS:
    m = [A[f"D={Dn}|chi={chi}"]["cs_minus_steer"] for chi in CHIS]
    lo = [A[f"D={Dn}|chi={chi}"]["ci"][0] for chi in CHIS]
    hi = [A[f"D={Dn}|chi={chi}"]["ci"][1] for chi in CHIS]
    ax1.plot(CHIS, m, marker="o", color=colmap[Dn], lw=2.2, ms=7, label=f"{Dn} drugs")
    ax1.fill_between(CHIS, lo, hi, color=colmap[Dn], alpha=0.15)
ax1.axhline(0, color="#444", lw=1.2, ls="--")
ax1.set_xlabel("cross-resistance  χ  (resistance to one drug partially protects against others)")
ax1.set_ylabel("CS-informed − steering  (gain in cure prob)")
ax1.set_title("A. Collateral sensitivity adds value only when\n≥3 drugs AND cross-resistance coincide")
ax1.legend(frameon=False, fontsize=9, title="drug count")
ax1.grid(alpha=0.25)
ax1.annotate("CS redundant with\nsimple steering", xy=(0.05, 0.0), xytext=(0.12, 0.09),
             fontsize=8.5, color="#555", arrowprops=dict(arrowstyle="->", color="#999"))

# Panel B: cure rates vs chi at D=4 (shows steering degrades, CS holds)
Dn = 4
for proto, col, lab in [("random", GREEN, "random cycling"), ("steer", BLUE, "resistance steering"),
                        ("cs", VERM, "CS-informed")]:
    y = [A[f"D={Dn}|chi={chi}"][proto] for chi in CHIS]
    ax2.plot(CHIS, y, marker="o", color=col, lw=2.2, ms=7, label=lab)
ax2.set_xlabel("cross-resistance  χ")
ax2.set_ylabel("cure probability")
ax2.set_title("B. Why: under cross-resistance, steering degrades\nbut CS-informed switching holds (D = 4)")
ax2.legend(frameon=False, fontsize=9); ax2.grid(alpha=0.25); ax2.set_ylim(0, 0.9)

fig.suptitle("Discovery #3 hardening — the boundary where collateral sensitivity actually matters "
             "(300 seeds, CS repeatability p=1)", fontsize=11.5, y=1.02)
fig.tight_layout()
figp = OUT / "fig_cs_multidrug.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
