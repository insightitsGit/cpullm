"""Analyze META.json: bootstrap CIs for the portfolio-vs-connectivity reconciliation."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "metacommunity_stability"
D = json.load(open(OUT / "META.json"))
C = D["cells"]
rng = np.random.default_rng(0)


def cell(tag, M, d, topo, rho):
    return C[f"{tag}|M={M}|d={d}|topo={topo}|rho={rho}"]


def ci_mean(x, B=10000):
    x = np.asarray(x); bs = rng.choice(x, (B, len(x))).mean(1)
    return float(x.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def ci_paired_diff(a, b, B=10000):
    a = np.asarray(a); b = np.asarray(b); dif = b - a
    bs = rng.choice(dif, (B, len(dif))).mean(1)
    return float(dif.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


DS = [0.0, 0.002, 0.01, 0.05, 0.2, 0.5]
TOPOS = ["complete", "ring", "star", "random"]
res = {}

# ---- A: regional insensitivity to connectivity vs local sensitivity ----
# regional spread across ALL d x topo cells (coefficient of variation of cell means)
reg_means = [np.mean(cell("A", 16, d, t, 0.0)["regional"]) for t in TOPOS for d in DS]
loc_means = [np.mean(cell("A", 16, d, t, 0.0)["local"]) for t in TOPOS for d in DS]
res["A_regional_cell_means_range"] = [float(min(reg_means)), float(max(reg_means))]
res["A_regional_cv_across_connectivity"] = float(np.std(reg_means) / np.mean(reg_means))
res["A_local_cell_means_range"] = [float(min(loc_means)), float(max(loc_means))]
res["A_local_cv_across_connectivity"] = float(np.std(loc_means) / np.mean(loc_means))
# local sensitivity to dispersal (paired: same seeds across d at complete)
m, ci = ci_paired_diff(cell("A", 16, 0.0, "complete", 0.0)["local"],
                       cell("A", 16, 0.5, "complete", 0.0)["local"])
res["A_local_dispersal_effect_d0_to_d0.5"] = {"delta": m, "ci": ci}
# regional sensitivity to dispersal (paired)
m, ci = ci_paired_diff(cell("A", 16, 0.0, "complete", 0.0)["regional"],
                       cell("A", 16, 0.5, "complete", 0.0)["regional"])
res["A_regional_dispersal_effect_d0_to_d0.5"] = {"delta": m, "ci": ci}
# topology effect on regional at fixed d=0.05 (unpaired spread)
topo_reg = {t: ci_mean(cell("A", 16, 0.05, t, 0.0)["regional"]) for t in TOPOS}
res["A_regional_by_topology_d0.05"] = topo_reg

# ---- B: portfolio scaling in patch count ----
Ms = [2, 4, 8, 16, 32, 64]
regB = {M: ci_mean(cell("B", M, 0.05, "complete", 0.0)["regional"]) for M in Ms}
locB = {M: ci_mean(cell("B", M, 0.05, "complete", 0.0)["local"]) for M in Ms}
res["B_regional_by_M"] = regB
res["B_local_by_M"] = locB
# log-log slope regional ~ M^beta, bootstrap over seeds
logM = np.log(Ms)
B = 5000; slopes = []
seedN = len(cell("B", 2, 0.05, "complete", 0.0)["regional"])
for _ in range(B):
    idx = rng.integers(0, seedN, seedN)
    y = [np.log(np.mean(np.asarray(cell("B", M, 0.05, "complete", 0.0)["regional"])[idx])) for M in Ms]
    slopes.append(np.polyfit(logM, y, 1)[0])
res["B_portfolio_loglog_slope"] = {"beta": float(np.mean(slopes)),
                                   "ci": [float(np.percentile(slopes, 2.5)), float(np.percentile(slopes, 97.5))],
                                   "note": "0.5 = ideal sqrt(M) portfolio; 0 = no averaging; 1 = perfectly independent CV-free"}
# contrast: regional gain M=2->64 vs the entire connectivity range in A
res["B_regional_gain_M2_to_M64"] = {"delta": float(regB[64][0] - regB[2][0])}

# ---- C: environmental correlation collapses the portfolio & flips dispersal ----
for rho in [0.0, 0.5, 0.9]:
    regC = {d: float(np.mean(cell("C", 16, d, "complete", rho)["regional"])) for d in DS}
    res[f"C_regional_vs_d_rho{rho}"] = regC
# regional vs rho at fixed moderate dispersal
m0, ci0 = ci_mean(cell("C", 16, 0.05, "complete", 0.0)["regional"])
m9, ci9 = ci_mean(cell("C", 16, 0.05, "complete", 0.9)["regional"])
res["C_correlation_collapse_rho0_to_rho0.9_d0.05"] = {"rho0": [m0, ci0], "rho0.9": [m9, ci9]}
# does dispersal become a liability at high rho? paired slope d=0 -> d=0.5 at rho=0.9
m, ci = ci_paired_diff(cell("C", 16, 0.0, "complete", 0.9)["regional"],
                       cell("C", 16, 0.5, "complete", 0.9)["regional"])
res["C_regional_dispersal_effect_rho0.9"] = {"delta": m, "ci": ci}

(OUT / "META_ANALYSIS.json").write_text(json.dumps(res, indent=1))

# ---- report ----
print("== A: regional is insensitive to connectivity; local is not ==")
print(f"  regional across all d x topo: range {res['A_regional_cell_means_range'][0]:.2f}-{res['A_regional_cell_means_range'][1]:.2f}"
      f"  (CV={res['A_regional_cv_across_connectivity']*100:.1f}%)")
print(f"  local    across all d x topo: range {res['A_local_cell_means_range'][0]:.2f}-{res['A_local_cell_means_range'][1]:.2f}"
      f"  (CV={res['A_local_cv_across_connectivity']*100:.1f}%)")
e = res["A_local_dispersal_effect_d0_to_d0.5"]; print(f"  LOCAL dispersal effect d0->0.5: +{e['delta']:.2f} CI{e['ci']}")
e = res["A_regional_dispersal_effect_d0_to_d0.5"]; print(f"  REGIONAL dispersal effect d0->0.5: {e['delta']:+.3f} CI{e['ci']}")
print("== B: portfolio in patch count ==")
for M in Ms: print(f"  M={M:<3} regional={regB[M][0]:.2f} CI{regB[M][1]}  local={locB[M][0]:.2f}")
b = res["B_portfolio_loglog_slope"]; print(f"  log-log slope beta={b['beta']:.3f} CI{b['ci']} (0.5=sqrt(M) portfolio)")
print("== C: environmental correlation collapses the portfolio ==")
for rho in [0.0, 0.5, 0.9]:
    v = res[f"C_regional_vs_d_rho{rho}"]
    print(f"  rho={rho}: regional vs d = " + ", ".join(f"{d}:{v[d]:.2f}" for d in DS))
e = res["C_regional_dispersal_effect_rho0.9"]; print(f"  dispersal effect at rho=0.9 (d0->0.5): {e['delta']:+.3f} CI{e['ci']}")
print(f"\nwrote {OUT/'META_ANALYSIS.json'}")
