"""Mediation analysis for the superposition double-edge sweep.

Tests the engine's bridge claim: feature sparsity jointly drives (a) training abruptness
and (b) adversarial vulnerability, with superposition (interference) as the shared
mediator. If superposition mediates, the abruptness<->vulnerability correlation should
collapse once we partial out the superposition metric.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "superposition_double_edge"


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    return float(np.corrcoef(x, y)[0, 1])


def partial(x, y, z):
    rxy, rxz, ryz = pearson(x, y), pearson(x, z), pearson(y, z)
    denom = np.sqrt(max(1 - rxz ** 2, 1e-12) * max(1 - ryz ** 2, 1e-12))
    return float((rxy - rxz * ryz) / denom), rxy, rxz, ryz


def main():
    d = json.loads((OUT / "SWEEP.json").read_text())
    runs = d["runs"]
    S = [r["sparsity"] for r in runs]
    interf = [r["interference"] for r in runs]
    abrupt = [r["abruptness"] for r in runs]
    vuln = [r["vulnerability"] for r in runs]
    sens = [r["sensitivity"] for r in runs]
    t95 = [r["t95"] for r in runs]

    # per-sparsity aggregates
    agg = {}
    for s in sorted(set(S)):
        idx = [i for i, v in enumerate(S) if v == s]
        agg[s] = {k: [float(np.mean([locals_[j][i] for i in idx])),
                      float(np.std([locals_[j][i] for i in idx]))]
                  for k, locals_ in dict(interference=interf, abruptness=abrupt,
                                         vulnerability=vuln, sensitivity=sens, t95=t95).items()}

    pr_av, r_av, r_ai, r_vi = partial(abrupt, vuln, interf)
    pr_sv, r_sv, r_si, _ = partial(sens, vuln, interf)   # sensitivity<->vuln given interf
    out = dict(
        n_runs=len(runs),
        sparsity_drives=dict(
            interference=pearson(S, interf), abruptness=pearson(S, abrupt),
            vulnerability=pearson(S, vuln), sensitivity=pearson(S, sens),
            t95=pearson(S, t95)),
        superposition_drives=dict(
            abruptness=pearson(interf, abrupt), vulnerability=pearson(interf, vuln),
            sensitivity=pearson(interf, sens)),
        mediation=dict(
            r_abruptness_vulnerability=r_av,
            partial_given_interference=pr_av,
            drop=r_av - pr_av,
            interpretation=("superposition mediates: the abruptness-vulnerability "
                            "correlation collapses when interference is partialled out"
                            if abs(pr_av) < 0.5 * abs(r_av) else
                            "partial correlation survives: not fully mediated by interference")),
        per_sparsity=agg)
    (OUT / "ANALYSIS.json").write_text(json.dumps(out, indent=1))

    print("=== sparsity -> each quantity (Pearson r) ===")
    for k, v in out["sparsity_drives"].items():
        print(f"  {k:14} r={v:+.3f}")
    print("\n=== superposition(interference) -> each (Pearson r) ===")
    for k, v in out["superposition_drives"].items():
        print(f"  {k:14} r={v:+.3f}")
    print("\n=== MEDIATION: abruptness <-> vulnerability ===")
    print(f"  raw r                         = {r_av:+.3f}")
    print(f"  partial r | interference      = {pr_av:+.3f}")
    print(f"  drop                          = {r_av - pr_av:+.3f}")
    print(f"  -> {out['mediation']['interpretation']}")
    print(f"\nwrote {OUT / 'ANALYSIS.json'}")


if __name__ == "__main__":
    main()
