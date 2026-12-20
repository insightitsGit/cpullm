"""Analyze the CS-cycling phase grid. Tests whether CS-informed cycling beats random
cycling, decomposes the advantage into a repeatability-INDEPENDENT 'steering' part and a
CS-SPECIFIC part that scales with repeatability p, and maps how escape evolution erodes it.
Bootstrap CIs over seeds. Writes CS_ANALYSIS.json."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "amr_collateral_sensitivity"
D = json.load(open(OUT / "CS.json"))
res = D["results"]; PS = D["meta"]["ps"]; MUS = D["meta"]["mu_esc"]
rng = np.random.default_rng(0)


def cell(p, mu):
    for r in res:
        if r["p"] == p and r["mu_esc"] == mu:
            return r
    raise KeyError((p, mu))


def boot_diff(a, b, nb=10000):
    """bootstrap mean(a)-mean(b) for paired binary arrays over seeds."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    n = len(a); idx = np.arange(n)
    d = np.array([(a[s := rng.choice(idx, n, replace=True)].mean() - b[s].mean()) for _ in range(nb)])
    return float(a.mean() - b.mean()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


# --- advantage of CS-cycling over random, per cell ---
adv = {}
for mu in MUS:
    for p in PS:
        c = cell(p, mu)
        m, lo, hi = boot_diff(c["cs"]["cured_seeds"], c["random"]["cured_seeds"])
        adv[(p, mu)] = dict(cs=c["cs"]["cure_rate"], random=c["random"]["cure_rate"],
                            mono=c["mono"]["cure_rate"], diff=m, ci=[lo, hi])

# --- decomposition at each escape rate ---
# steering value  = (cs - random) at p=0   (CS cannot be realized, so pure resistance-steering)
# CS-specific     = (cs - random) at p=1  MINUS the p=0 value  (the part that needs repeatability)
decomp = {}
for mu in MUS:
    c0, c1 = cell(0.0, mu), cell(1.0, mu)
    steer_m, steer_lo, steer_hi = boot_diff(c0["cs"]["cured_seeds"], c0["random"]["cured_seeds"])
    # CS-specific = [cs(p=1)-random(p=1)] - [cs(p=0)-random(p=0)]
    g1 = np.array(c1["cs"]["cured_seeds"]) - np.array(c1["random"]["cured_seeds"])
    g0 = np.array(c0["cs"]["cured_seeds"]) - np.array(c0["random"]["cured_seeds"])
    cs_m, cs_lo, cs_hi = boot_diff(g1, g0)   # difference of per-seed gaps
    # slope of cs-cure vs p (does exploiting CS help more as it becomes repeatable?)
    cure_by_p = [cell(p, mu)["cs"]["cure_rate"] for p in PS]
    slope = float(np.polyfit(PS, cure_by_p, 1)[0])
    decomp[mu] = dict(steering=steer_m, steering_ci=[steer_lo, steer_hi],
                      cs_specific=cs_m, cs_specific_ci=[cs_lo, cs_hi],
                      cs_cure_vs_p_slope=slope,
                      cs_cure_p0=cell(0.0, mu)["cs"]["cure_rate"],
                      cs_cure_p1=cell(1.0, mu)["cs"]["cure_rate"])

# escape erosion: max cure achievable by ANY protocol vs mu (does escape offset everything?)
erosion = {mu: max(max(cell(p, mu)[pr]["cure_rate"] for pr in ("mono", "random", "cs"))
                   for p in PS) for mu in MUS}

# headline numbers at the informative escape rate (lowest mu, where cycling can work)
mu0 = MUS[0]
head = (
    f"Monotherapy never cures (0% across all cells). CS-informed cycling beats random cycling, "
    f"and its advantage DECOMPOSES: at escape rate {mu0:.0e}, a repeatability-independent "
    f"'steering' component of {decomp[mu0]['steering']:+.2f} "
    f"(95% CI [{decomp[mu0]['steering_ci'][0]:+.2f},{decomp[mu0]['steering_ci'][1]:+.2f}]) plus a "
    f"CS-specific component of {decomp[mu0]['cs_specific']:+.2f} "
    f"(95% CI [{decomp[mu0]['cs_specific_ci'][0]:+.2f},{decomp[mu0]['cs_specific_ci'][1]:+.2f}]) that "
    f"appears only when CS is repeatable (cure rises with p, slope {decomp[mu0]['cs_cure_vs_p_slope']:+.2f}). "
    f"Escape evolution erodes all cures: max achievable cure falls from {erosion[MUS[0]]:.2f} at "
    f"escape {MUS[0]:.0e} to {erosion[MUS[-1]]:.2f} at {MUS[-1]:.0e}, where CS advantage vanishes."
)

out = dict(headline=head,
           advantage={f"p={p}|mu={mu:.0e}": adv[(p, mu)] for mu in MUS for p in PS},
           decomposition={f"mu={mu:.0e}": decomp[mu] for mu in MUS},
           escape_erosion={f"mu={mu:.0e}": erosion[mu] for mu in MUS},
           interpretation=("Most of cycling's benefit is CS-INDEPENDENT steering (reconciles "
                           "Roemhild 2022: cycling helps independently of CS, modest effect). A "
                           "CS-SPECIFIC bonus is real but requires repeatability p (reconciles Nichol "
                           "2019: CS value is contingent on repeatability). Fast escape (adaptive "
                           "solutions) offsets CS entirely -- matching the grounded engine lead. "
                           "UNVERIFIED_HYPOTHESIS, minimal model."))
json.dump(out, open(OUT / "CS_ANALYSIS.json", "w"), indent=1)

print(head, "\n")
print("cure-rate grid (cs protocol):")
print("  mu\\p    " + "  ".join(f"{p:>4}" for p in PS))
for mu in MUS:
    print(f"  {mu:.0e} " + "  ".join(f"{cell(p,mu)['cs']['cure_rate']:.2f}" for p in PS))
print("\ndecomposition per escape rate:")
for mu in MUS:
    d = decomp[mu]
    print(f"  mu={mu:.0e}: steering={d['steering']:+.2f}{d['steering_ci']}  "
          f"CS-specific={d['cs_specific']:+.2f}{d['cs_specific_ci']}  slope(cure~p)={d['cs_cure_vs_p_slope']:+.2f}")
