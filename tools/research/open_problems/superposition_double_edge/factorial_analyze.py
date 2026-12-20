#!/usr/bin/env python3
"""Analyze the sparsity x width factorial.

Thesis under test (reviewer handoff P2.1/P2.3): there are two kinds of
superposition. Input SPARSITY and capacity PRESSURE (narrowing width) both
push a model into a superposed regime, but they have OPPOSITE efficiency
signatures on training speed. If true, the sign of the
interference->training-speed relationship flips between the two axes.

Reads FACTORIAL.json, writes FACTORIAL_ANALYSIS.json.
Pure-numpy Spearman (no scipy dependency).
"""
import json
import os
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
OUT = os.path.join(ROOT, "output", "open_problems", "superposition_double_edge")
SRC = os.path.join(OUT, "FACTORIAL.json")
DST = os.path.join(OUT, "FACTORIAL_ANALYSIS.json")


def rankdata(a):
    a = np.asarray(a, float)
    order = a.argsort()
    ranks = np.empty(len(a), float)
    ranks[order] = np.arange(len(a), dtype=float)
    # average ties
    _, inv, counts = np.unique(a, return_inverse=True, return_counts=True)
    sums = np.zeros(len(counts))
    np.add.at(sums, inv, ranks)
    means = sums / counts
    return means[inv] + 1.0


def spearman(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3:
        return float("nan")
    rx, ry = rankdata(x), rankdata(y)
    rx -= rx.mean()
    ry -= ry.mean()
    denom = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    if denom == 0:
        return float("nan")
    return float((rx * ry).sum() / denom)


def main():
    data = json.load(open(SRC))
    runs = data["runs"]
    widths = data["meta"]["widths"]
    sparsities = data["meta"]["sparsities"]

    # ---- seed-averaged cell means -----------------------------------------
    cell = defaultdict(lambda: defaultdict(list))
    for r in runs:
        key = (r["m"], r["S"])
        for f in ("interference", "t95", "alpha", "vulnerability"):
            cell[key][f].append(r[f])
    cellmean = {k: {f: float(np.mean(v)) for f, v in d.items()} for k, d in cell.items()}

    def tab(field):
        return {
            f"m={m}": {f"S={S}": round(cellmean[(m, S)][field], 4) for S in sparsities}
            for m in widths
        }

    # m=40 has width >= n(=40): no bottleneck, interference ~ 0. The FGSM
    # vulnerability ratio divides by a near-zero clean loss there and explodes
    # (hundreds to tens of thousands) -> a measurement artifact, not a real
    # robustness signal. We flag that regime and exclude it from vuln claims.
    DEGENERATE_WIDTH = max(widths)  # 40 == n
    clean = [r for r in runs if r["m"] != DEGENERATE_WIDTH]

    # ---- Axis 1: SPARSITY (vary S within each fixed width) -----------------
    within_width = {}
    for m in widths:
        rows = [r for r in runs if r["m"] == m]
        rows.sort(key=lambda r: r["S"])
        within_width[f"m={m}"] = {
            "spearman_interf_t95": spearman([r["interference"] for r in rows],
                                            [r["t95"] for r in rows]),
            "spearman_interf_vuln": spearman([r["interference"] for r in rows],
                                             [r["vulnerability"] for r in rows]),
            "spearman_interf_alpha": spearman([r["interference"] for r in rows],
                                              [r["alpha"] for r in rows]),
            "spearman_S_interf": spearman([r["S"] for r in rows],
                                          [r["interference"] for r in rows]),
        }

    # ---- Axis 2: CAPACITY PRESSURE (vary width within each fixed S) --------
    # Use clean widths only (exclude degenerate m==n) for the vuln leg.
    within_sparsity = {}
    for S in sparsities:
        rows_all = [r for r in runs if r["S"] == S]
        rows_all.sort(key=lambda r: r["m"])
        rows_cln = [r for r in clean if r["S"] == S]
        rows_cln.sort(key=lambda r: r["m"])
        within_sparsity[f"S={S}"] = {
            # interference vs t95 across widths: positive => more superposition
            # (from narrowing) goes WITH slower training -> opposite sign to axis 1
            "spearman_interf_t95": spearman([r["interference"] for r in rows_all],
                                            [r["t95"] for r in rows_all]),
            "spearman_width_interf": spearman([r["m"] for r in rows_all],
                                              [r["interference"] for r in rows_all]),
            "spearman_width_t95": spearman([r["m"] for r in rows_all],
                                           [r["t95"] for r in rows_all]),
            "spearman_interf_vuln_cleanwidths": spearman(
                [r["interference"] for r in rows_cln],
                [r["vulnerability"] for r in rows_cln]),
        }

    # ---- Decisive summary: the sign flip -----------------------------------
    # Pool the within-width interf->t95 correlations (sparsity axis) and the
    # within-sparsity interf->t95 correlations (capacity axis) and show the
    # sign is systematically opposite.
    sparsity_axis_signs = [within_width[f"m={m}"]["spearman_interf_t95"] for m in widths]
    capacity_axis_signs = [within_sparsity[f"S={S}"]["spearman_interf_t95"]
                           for S in sparsities]

    summary = {
        "thesis": ("Two kinds of superposition. Sparsity-induced superposition "
                   "speeds training (interference<->t95 NEGATIVE within a fixed "
                   "width). Capacity-pressure-induced superposition (narrowing) "
                   "accompanies SLOWER training (interference<->t95 POSITIVE "
                   "across widths at fixed sparsity). The sign flips between "
                   "the two axes -> opposite efficiency signatures."),
        "sparsity_axis_interf_t95_spearman": [round(x, 3) for x in sparsity_axis_signs],
        "sparsity_axis_mostly_negative": bool(np.nanmean(sparsity_axis_signs) < 0),
        "capacity_axis_interf_t95_spearman": [round(x, 3) for x in capacity_axis_signs],
        "capacity_axis_mostly_positive": bool(np.nanmean(capacity_axis_signs) > 0),
        "sign_flip_confirmed": bool(np.nanmean(sparsity_axis_signs) < 0
                                    and np.nanmean(capacity_axis_signs) > 0),
        "both_knobs_induce_superposition": {
            "sparsity_raises_interference": bool(
                np.nanmean([within_width[f"m={m}"]["spearman_S_interf"]
                            for m in widths]) > 0),
            "narrowing_raises_interference": bool(
                np.nanmean([within_sparsity[f"S={S}"]["spearman_width_interf"]
                            for S in sparsities[1:]]) < 0),
        },
        "degenerate_width_note": (
            f"m={DEGENERATE_WIDTH} (width>=n): no bottleneck, interference~0, "
            "FGSM vulnerability ratio divides by ~0 clean loss and explodes "
            "(artifact). Excluded from all vulnerability claims."),
    }

    result = {
        "meta": data["meta"],
        "cell_means": {
            "interference": tab("interference"),
            "t95": tab("t95"),
            "alpha": tab("alpha"),
            "vulnerability_raw": tab("vulnerability"),
        },
        "within_width_sparsity_axis": within_width,
        "within_sparsity_capacity_axis": within_sparsity,
        "summary": summary,
    }
    json.dump(result, open(DST, "w"), indent=1)
    print("wrote", DST)
    print("\n=== SIGN-FLIP TEST (interference <-> t95) ===")
    print("sparsity axis (within width):   ", summary["sparsity_axis_interf_t95_spearman"],
          "-> mostly NEGATIVE:", summary["sparsity_axis_mostly_negative"])
    print("capacity axis (within sparsity):", summary["capacity_axis_interf_t95_spearman"],
          "-> mostly POSITIVE:", summary["capacity_axis_mostly_positive"])
    print("SIGN FLIP CONFIRMED:", summary["sign_flip_confirmed"])
    print("both knobs induce superposition:", summary["both_knobs_induce_superposition"])


if __name__ == "__main__":
    main()
