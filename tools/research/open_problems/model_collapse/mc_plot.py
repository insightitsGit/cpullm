"""Figure for Discovery #5: collapse is a knife-edge at zero real data; any fresh real fraction
bounds it; residual error ~ (N*gamma)^-1/2; accumulation stays bounded."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
D = json.load(open(OUT / "MC.json")); C = D["cells"]
A = json.load(open(OUT / "MC_ANALYSIS.json"))
BLUE, VERM, GREEN, ORANGE, GREY, PURPLE = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999", "#CC79A7"

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.5, 4.5))

# Panel A: W2 trajectories
gens = np.arange(1, D["meta"]["G"] + 1)
traj = [("replace", VERM, "replace (all synthetic)"),
        ("fixed_frac|g=0.01", ORANGE, "1% fresh real"),
        ("fixed_frac|g=0.05", BLUE, "5% fresh real"),
        ("fixed_frac|g=0.2", GREEN, "20% fresh real"),
        ("accum_gerst", PURPLE, "accumulate (keep real)")]
for key, col, lab in traj:
    ax1.plot(gens, C[key]["w2_mean"], color=col, lw=2.2, label=lab)
ax1.set_xlabel("generation (retraining round)")
ax1.set_ylabel("distance from truth  (Wasserstein-2)")
ax1.set_title("A. Only pure replacement runs away;\nany real inflow plateaus")
ax1.legend(frameon=False, fontsize=8.5, loc="upper left")
ax1.grid(alpha=0.25)
ax1.annotate("collapse\n(variance → 0)", xy=(300, C["replace"]["w2_mean"][-1]), xytext=(150, 0.95),
             fontsize=8.5, color=VERM)

# Panel B: knife-edge — steady-state error vs gamma
GAMMAS = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]
y = [A["knife_edge"][str(g)]["w2_final"] for g in GAMMAS]
lo = [A["knife_edge"][str(g)]["ci"][0] for g in GAMMAS]
hi = [A["knife_edge"][str(g)]["ci"][1] for g in GAMMAS]
ax2.plot(GAMMAS, y, "o-", color=BLUE, lw=2.2, ms=6)
ax2.fill_between(GAMMAS, lo, hi, color=BLUE, alpha=0.2)
ax2.axhline(A["accumulation"]["accum_gerst"]["w2_final"], color=PURPLE, ls="--", lw=1.8,
            label="accumulate (keep real)")
ax2.scatter([0.0015], [A["replace"]["w2_final"]], color=VERM, s=60, zorder=5)
ax2.annotate("γ = 0: runaway\ncollapse (unbounded)", xy=(0.0015, A["replace"]["w2_final"]),
             xytext=(0.0025, 0.75), fontsize=8.5, color=VERM,
             arrowprops=dict(arrowstyle="->", color=VERM))
ax2.set_xscale("log")
ax2.set_xlabel("fresh real-data fraction  γ  (log)")
ax2.set_ylabel("steady-state distance from truth")
ax2.set_title("B. No critical fraction: the knife-edge\nis exactly at γ = 0")
ax2.legend(frameon=False, fontsize=8.5, loc="upper right")
ax2.grid(alpha=0.25)

# Panel C: scaling law
pts = A["scaling"]["points"]
xg = np.array([p["N_gamma"] for p in pts]); yv = np.array([p["w2_steady"] for p in pts])
ax3.scatter(xg, yv, color=BLUE, s=48, zorder=5, label="simulations")
xx = np.linspace(xg.min(), xg.max(), 50)
beta = A["scaling"]["loglog_slope_beta"]; pref = A["scaling"]["prefactor_exp"]
ax3.plot(xx, pref * xx ** beta, color=VERM, lw=2, label=f"fit: slope {beta:.2f}")
ax3.plot(xx, yv[0]*(xx/xg[0])**-0.5, color=GREY, ls="--", lw=1.6, label="ideal 1/√(Nγ)  (slope −0.5)")
ax3.set_xscale("log"); ax3.set_yscale("log")
ax3.set_xlabel("real samples per generation  N·γ  (log)")
ax3.set_ylabel("steady-state distance (log)")
ax3.set_title("C. Residual degradation is bounded and\nscales as (N·γ)^−½")
ax3.legend(frameon=False, fontsize=8.5)
ax3.grid(alpha=0.25, which="both")

fig.suptitle("Discovery #5 — AI 'model collapse' is a knife-edge at zero real data, not an inevitable "
             "fate: any persistent real-data inflow bounds it (200 seeds)", fontsize=11, y=1.02)
fig.tight_layout()
figp = OUT / "fig_model_collapse.png"
fig.savefig(figp, dpi=150, bbox_inches="tight")
print("wrote", figp)
