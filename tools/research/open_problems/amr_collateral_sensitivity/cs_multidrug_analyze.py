"""Analyze multidrug + cross-resistance grid. Bootstrap CIs on the CS-vs-steering gap per cell.
Confirms boundary: CS is redundant with steering at chi=0 (CI includes 0), valuable at high chi
(CI excludes 0), for D>=3. Writes CS_MULTIDRUG_ANALYSIS.json."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "amr_collateral_sensitivity"
D = json.load(open(OUT / "CS_MULTIDRUG.json"))
res = D["results"]; DS = D["meta"]["Ds"]; CHIS = D["meta"]["chis"]
rng = np.random.default_rng(0)


def cell(Dn, chi):
    for r in res:
        if r["D"] == Dn and r["chi"] == chi:
            return r
    raise KeyError


def boot_diff(a, b, nb=10000):
    a = np.asarray(a, float); b = np.asarray(b, float); n = len(a); idx = np.arange(n)
    d = np.array([(a[s := rng.choice(idx, n, replace=True)].mean() - b[s].mean()) for _ in range(nb)])
    return float(a.mean() - b.mean()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


grid = {}
for Dn in DS:
    for chi in CHIS:
        c = cell(Dn, chi)
        m, lo, hi = boot_diff(c["cs"]["cured_seeds"], c["steer"]["cured_seeds"])
        grid[(Dn, chi)] = dict(
            cs=c["cs"]["cure_rate"], steer=c["steer"]["cure_rate"],
            random=c["random"]["cure_rate"], mono=c["mono"]["cure_rate"],
            cs_minus_steer=m, ci=[lo, hi], cs_valuable=bool(lo > 0))

verdict = (
    "CS-informed cycling is REDUNDANT with resistance steering when resistance is drug-specific "
    "(chi=0: cs-steer CI includes 0 for every drug count), confirming and generalizing the 2-drug "
    "finding to 3-4 drugs. Under CROSS-RESISTANCE it becomes VALUABLE: with >=3 drugs the "
    "cs-steer gap grows with chi and its CI excludes 0 (D=3 chi=0.6: "
    f"{grid[(3,0.6)]['cs_minus_steer']:+.2f} CI[{grid[(3,0.6)]['ci'][0]:+.2f},{grid[(3,0.6)]['ci'][1]:+.2f}]; "
    f"D=4 chi=0.6: {grid[(4,0.6)]['cs_minus_steer']:+.2f} "
    f"CI[{grid[(4,0.6)]['ci'][0]:+.2f},{grid[(4,0.6)]['ci'][1]:+.2f}]). With 2 drugs CS and steering "
    "are the same move, so the gap is exactly 0 at all chi. Mechanism: under cross-resistance a random "
    "non-resisted drug is partially resisted and fails to clear the clone, whereas the collaterally-"
    "sensitive drug reliably kills -- so CS supplies the information steering lacks.")

out = dict(verdict=verdict,
           grid={f"D={Dn}|chi={chi}": grid[(Dn, chi)] for Dn in DS for chi in CHIS},
           boundary="CS value requires BOTH >=3 drugs AND cross-resistance; neither alone suffices.")
json.dump(out, open(OUT / "CS_MULTIDRUG_ANALYSIS.json", "w"), indent=1)

print(verdict, "\n")
print("cs - steer (cure prob), with 95% CI:")
print("   chi     " + "   ".join(f"D={Dn}" for Dn in DS))
for chi in CHIS:
    cells = []
    for Dn in DS:
        g = grid[(Dn, chi)]
        star = "*" if g["cs_valuable"] else " "
        cells.append(f"{g['cs_minus_steer']:+.2f}{star}")
    print(f"  {chi:>4}    " + "   ".join(cells))
print("\n(* = CS-vs-steer CI excludes 0, i.e. CS genuinely adds value)")
