"""Corrected statistics for the main sparsity sweep (reviewer item P2.2).

The earlier write-up used Pearson r across all 40 runs, which mostly reflects the shared
monotone trend in the swept variable and overstates what was measured. Here we instead:
  - aggregate to the 8 sparsity LEVELS (mean over 5 seeds), and
  - report Spearman rank correlation over those 8 levels (monotonicity), which is the
    honest statement for a designed sweep,
and we drop the partial-correlation / mediation framing entirely.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parents[4] / "output" / "open_problems" / "superposition_double_edge"


def spearman(x, y):
    xr = np.argsort(np.argsort(x)); yr = np.argsort(np.argsort(y))
    return float(np.corrcoef(xr, yr)[0, 1])


def main():
    d = json.loads((OUT / "SWEEP.json").read_text())
    runs = d["runs"]
    levels = sorted(set(r["sparsity"] for r in runs))
    def lvlmean(k):
        return np.array([np.mean([r[k] for r in runs if r["sparsity"] == s]) for s in levels])
    S = np.array(levels)
    interf = lvlmean("interference"); t95 = lvlmean("t95")
    alpha = lvlmean("power_law_alpha"); vuln = lvlmean("vulnerability")

    out = dict(
        note=("Spearman rank correlation over the 8 sparsity LEVEL-means (n=8), not Pearson "
              "over 40 runs. Partial-correlation/mediation framing dropped."),
        n_levels=len(levels), levels=levels,
        level_means=dict(interference=interf.round(3).tolist(), t95=t95.round(0).tolist(),
                         power_law_alpha=alpha.round(3).tolist(), vulnerability=vuln.round(3).tolist()),
        spearman_vs_sparsity=dict(interference=round(spearman(S, interf), 3),
                                  speed=round(spearman(S, -t95), 3),
                                  power_law_alpha=round(spearman(S, alpha), 3),
                                  vulnerability=round(spearman(S, vuln), 3)),
        spearman_vs_superposition=dict(speed=round(spearman(interf, -t95), 3),
                                       power_law_alpha=round(spearman(interf, alpha), 3),
                                       vulnerability=round(spearman(interf, vuln), 3)),
    )
    (OUT / "STATS_FIX.json").write_text(json.dumps(out, indent=1))
    print("levels:", levels)
    print("level-mean interference:", out["level_means"]["interference"])
    print("level-mean t95        :", out["level_means"]["t95"])
    print("level-mean alpha      :", out["level_means"]["power_law_alpha"])
    print("level-mean vuln       :", out["level_means"]["vulnerability"])
    print("Spearman vs sparsity      :", out["spearman_vs_sparsity"])
    print("Spearman vs superposition :", out["spearman_vs_superposition"])
    print("wrote", OUT / "STATS_FIX.json")


if __name__ == "__main__":
    main()
