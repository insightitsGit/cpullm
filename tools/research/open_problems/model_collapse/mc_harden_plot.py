"""Hardening figure: knife-edge survives sampling bias (H2) and multimodal distributions (H1);
accumulation does not collapse even at 2000 generations (H3)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
H = json.load(open(OUT / "MC_HARDEN.json"))["cells"]
Gm = json.load(open(OUT / "MC_GMM.json"))["cells"]
BLUE, VERM, GREEN, ORANGE, GREY, PURPLE = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999", "#CC79A7"

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.5, 4.5))

# Panel A: H2 bias -- sd_steady vs gamma for each kappa
GAMMAS = [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5]
xg = [g if g > 0 else 0.004 for g in GAMMAS]
for kappa, col in [(1.0, GREEN), (0.95, BLUE), (0.9, ORANGE), (0.8, VERM)]:
    y = [H[f"bias|kappa={kappa}|g={g}"]["sd_steady"] for g in GAMMAS]
    ax1.plot(xg, y, "o-", color=col, lw=2.2, ms=6, label=f"κ = {kappa}" + (" (unbiased)" if kappa == 1.0 else ""))
ax1.set_xscale("log")
ax1.set_xlabel("fresh real-data fraction  γ  (log)")
ax1.set_ylabel("retained std-dev at steady state  (1 = truth)")
ax1.set_title("A. Sampling bias worsens the plateau but\ndoes NOT move the knife-edge off γ = 0")
ax1.legend(frameon=False, fontsize=8.5, title="sampling bias", loc="lower right")
ax1.grid(alpha=0.25); ax1.set_ylim(-0.03, 1.05)
ax1.annotate("all biases collapse\nonly at γ = 0", xy=(0.004, 0.0), xytext=(0.006, 0.42),
             fontsize=8, color=GREY)

# Panel B: H1 multimodal -- minority-mode weight vs gamma
GA = [0.0, 0.02, 0.05, 0.1, 0.2]
xb = [g if g > 0 else 0.004 for g in GA]
yw = [Gm[f"fixed_frac|g={g}"]["minw_steady"] for g in GA]
ax2.plot(xb, yw, "o-", color=BLUE, lw=2.2, ms=7, label="fixed real fraction")
ax2.axhline(Gm["accum_gerst"]["minw_steady"], color=PURPLE, ls="--", lw=1.8, label="accumulate")
ax2.axhline(0.5, color=GREY, ls=":", lw=1.4, label="truth (0.5)")
ax2.scatter([0.004], [Gm["replace"]["minw_steady"]], color=VERM, s=55, zorder=5)
ax2.set_xscale("log")
ax2.set_xlabel("fresh real-data fraction  γ  (log)")
ax2.set_ylabel("minority-mode weight  (rare events; truth 0.5)")
ax2.set_title("B. Multimodal: rare modes vanish at γ = 0,\nare preserved by any real inflow")
ax2.legend(frameon=False, fontsize=8.5, loc="lower right")
ax2.grid(alpha=0.25); ax2.set_ylim(0, 0.55)

# Panel C: H3 long horizon
for key, col, lab in [("long|accum_gerst", PURPLE, "accumulate"),
                      ("long|fixed_g=0.05", BLUE, "5% fresh real"),
                      ("long|replace", VERM, "replace (all synthetic)")]:
    y = H[key]["sd_mean"]; x = np.linspace(1, 2000, len(y))
    ax3.plot(x, y, color=col, lw=2.2, label=lab)
ax3.set_xlabel("generation  (up to 2000)")
ax3.set_ylabel("retained std-dev  (1 = truth)")
ax3.set_title("C. Accumulation stays flat to 2000 gens:\nit prevents collapse, not merely delays it")
ax3.legend(frameon=False, fontsize=8.5, loc="center right")
ax3.grid(alpha=0.25); ax3.set_ylim(-0.03, 1.08)

fig.suptitle("Discovery #5 hardening — the knife-edge at zero real data survives sampling bias and "
             "multimodality; accumulation genuinely prevents collapse", fontsize=10.8, y=1.02)
fig.tight_layout()
figp = OUT / "fig_model_collapse_harden.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
