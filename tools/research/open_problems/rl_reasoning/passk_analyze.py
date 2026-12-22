"""Analyze the pass@k sharpening-vs-expansion sweep: the (eps, D) regime phase boundary (critical
expansion eps* per diversity ceiling D), the closed-form eps*(D) = 1/m(D) - 1, and how the crossover
budget k* scales with D. Writes PASSK_ANALYSIS.json. UNVERIFIED_HYPOTHESIS."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "rl_reasoning"
R = json.load(open(OUT / "PASSK.json"))
cells, meta = R["cells"], R["meta"]
EPS = meta["eps"]; DIV = meta["div"]; Q0 = meta["Q0"]


def asym(eps, D):
    return cells[f"eps={eps}|D={D}"]["asym_gap"]["mean"]


# critical eps*(D): linear interpolation of asym_gap(eps) crossing zero, per D
crit = {}
for D in DIV:
    gaps = [asym(e, D) for e in EPS]
    estar = None
    for i in range(len(EPS) - 1):
        g0, g1 = gaps[i], gaps[i + 1]
        if g0 <= 0 <= g1:                       # crosses from sharpening to expansion
            t = -g0 / (g1 - g0) if g1 != g0 else 0.0
            estar = EPS[i] + t * (EPS[i + 1] - EPS[i]); break
    if estar is None:
        estar = 0.0 if gaps[0] > 0 else float("inf")
    crit[D] = dict(eps_star_interp=estar, asym_at_eps0=gaps[0])

# closed form: expansion iff m(D)*(Q0 + eps*(1-Q0)) > Q0  =>  eps* = (Q0/m - Q0)/(1-Q0).
# recover m(D) from the eps=0 asymptote: rl_asym(eps=0) = m(D)*Q0  => m = rl_asym/Q0.
for D in DIV:
    ra0 = cells[f"eps=0.0|D={D}"]["rl_asym"]["mean"]
    m = ra0 / Q0
    eps_star_cf = (Q0 / m - Q0) / (1 - Q0) if m > 0 else float("inf")
    crit[D]["m_D"] = m
    crit[D]["eps_star_closed_form"] = eps_star_cf

# crossover budget k* scaling with D at eps=0 (sharpening regime)
kstar = {D: cells[f"eps=0.0|D={D}"]["kstar_median"] for D in DIV}

summary = {
    "meta": {k: meta[k] for k in ("N", "Q0", "BETA", "A", "B", "seeds", "eps", "div")},
    "critical_expansion": crit,
    "kstar_eps0": kstar,
    "phase_table": {k: {"regime": cells[k]["regime"],
                        "pass1_gap": round(cells[k]["pass1_gap"]["mean"], 4),
                        "asym_gap": round(cells[k]["asym_gap"]["mean"], 4),
                        "asym_gap_ci": [round(cells[k]["asym_gap"]["lo"], 4),
                                        round(cells[k]["asym_gap"]["hi"], 4)],
                        "frac_crosses": cells[k]["frac_crosses"],
                        "kstar_median": cells[k]["kstar_median"]} for k in cells},
}
# verdict
verdict = {
    "both_regimes_present": len({cells[k]["regime"] for k in cells} & {"sharpening", "expansion"}) == 2,
    "eps0_is_sharpening_or_neutral": all(asym(0.0, D) <= 1e-3 for D in DIV),
    "kstar_grows_with_D": all(kstar[DIV[i]] <= kstar[DIV[i + 1]] or kstar[DIV[i+1]] < 0
                              for i in range(len(DIV) - 1)),
    "eps_star_falls_with_D": all(crit[DIV[i]]["eps_star_closed_form"] >= crit[DIV[i + 1]]["eps_star_closed_form"]
                                 for i in range(len(DIV) - 1)),
}
summary["verdict"] = verdict

print(f"{'D (diversity ceiling)':>22} {'m(D)':>7} {'eps*(closed)':>13} {'eps*(interp)':>13} {'k*(eps=0)':>12}")
for D in DIV:
    c = crit[D]
    print(f"{D:>22} {c['m_D']:>7.3f} {c['eps_star_closed_form']:>13.3f} {c['eps_star_interp']:>13.3f} "
          f"{kstar[D]:>12.0f}")
print("\nverdict:", json.dumps(verdict, indent=2))
(OUT / "PASSK_ANALYSIS.json").write_text(json.dumps(summary, indent=2))
print("\nwrote PASSK_ANALYSIS.json")
