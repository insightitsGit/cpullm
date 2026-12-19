"""2x2 factorial grokking sweep + interaction analysis.

Factor A (optimizer): adamw | muon
Factor B (misalignment via train-data fraction): LOW frac = misaligned (strong grokking),
         HIGH frac = more aligned (weaker/faster grokking).
Response: grok_step (first step val_acc >= 0.9); lower = grokks sooner.

Tests the engine-surfaced UNVERIFIED_HYPOTHESIS: optimizer (Muon) and misalignment
jointly drive grokking and their effects COMPOUND (non-additive interaction) -- i.e.
Muon's acceleration depends on the misalignment level.

Writes each run's JSON and a SUMMARY.json with cell means and the interaction contrast.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
from statistics import mean, pstdev

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grok_run import run  # noqa: E402

OUT = Path(__file__).resolve().parents[4] / "output" / "open_problems" / "grokking_2x2"
FRAC_LOW, FRAC_HIGH = 0.3, 0.5
SEEDS = [0, 1, 2]
STEPS = 45000
# Per-optimizer hyperparameters, each tuned to a sensible grokking regime at frac=0.3.
# Reported transparently: the optimizer MAIN effect is thus confounded by (lr, wd); the
# INTERACTION (does misalignment shift the two optimizers differently) is the clean claim.
OPT_CFG = {"adamw": dict(lr=1e-3, wd=2.0), "muon": dict(lr=3e-2, wd=0.5)}


def cell(opt, frac, seeds):
    rows = []
    cfg = OPT_CFG[opt]
    for sd in seeds:
        r = run(opt, frac, sd, p=71, wd=cfg["wd"], lr=cfg["lr"], steps=STEPS)
        slim = {k: v for k, v in r.items() if k != "trajectory"}
        rows.append(r)
        (OUT / f"run_{opt}_f{frac}_s{sd}.json").write_text(json.dumps(r))
        print(f"  {opt} frac={frac} seed={sd}: grok_step={r['grok_step']} "
              f"gap={r['grok_gap']} final_test={r['final_test_acc']:.3f} ({r['wall_s']}s)", flush=True)
    return rows


def grok_mean(rows, cap):
    # treat "did not grok within budget" as the cap (right-censored) for a conservative mean
    vals = [(r["grok_step"] if r["grok_step"] is not None else cap) for r in rows]
    return mean(vals), pstdev(vals), sum(1 for r in rows if r["grok_step"] is None)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cells = {}
    for opt in ("adamw", "muon"):
        for frac in (FRAC_LOW, FRAC_HIGH):
            print(f"=== cell opt={opt} frac={frac} ===", flush=True)
            cells[(opt, frac)] = cell(opt, frac, SEEDS)

    cap = STEPS
    m = {k: grok_mean(v, cap) for k, v in cells.items()}
    # main effects & interaction on grok_step (lower = faster grokking)
    A_mu = (m[("muon", FRAC_LOW)][0] + m[("muon", FRAC_HIGH)][0]) / 2
    A_ad = (m[("adamw", FRAC_LOW)][0] + m[("adamw", FRAC_HIGH)][0]) / 2
    B_lo = (m[("adamw", FRAC_LOW)][0] + m[("muon", FRAC_LOW)][0]) / 2
    B_hi = (m[("adamw", FRAC_HIGH)][0] + m[("muon", FRAC_HIGH)][0]) / 2
    # interaction = (effect of Muon at LOW misalignment) - (effect of Muon at HIGH misalignment)
    muon_effect_low = m[("adamw", FRAC_LOW)][0] - m[("muon", FRAC_LOW)][0]
    muon_effect_high = m[("adamw", FRAC_HIGH)][0] - m[("muon", FRAC_HIGH)][0]
    interaction = muon_effect_low - muon_effect_high

    summary = dict(
        factors=dict(optimizer=["adamw", "muon"], frac=[FRAC_LOW, FRAC_HIGH], seeds=SEEDS, steps=STEPS, opt_cfg=OPT_CFG),
        cell_grok_step_mean={f"{o}|{f}": round(m[(o, f)][0], 1) for o in ("adamw", "muon") for f in (FRAC_LOW, FRAC_HIGH)},
        cell_grok_step_sd={f"{o}|{f}": round(m[(o, f)][1], 1) for o in ("adamw", "muon") for f in (FRAC_LOW, FRAC_HIGH)},
        cell_nongrok_count={f"{o}|{f}": m[(o, f)][2] for o in ("adamw", "muon") for f in (FRAC_LOW, FRAC_HIGH)},
        main_effect_optimizer_muon_minus_adamw=round(A_mu - A_ad, 1),
        main_effect_misalignment_high_minus_low=round(B_hi - B_lo, 1),
        muon_acceleration_at_low_misalignment=round(muon_effect_low, 1),
        muon_acceleration_at_high_misalignment=round(muon_effect_high, 1),
        interaction_low_minus_high=round(interaction, 1),
        reading="interaction>0 means Muon accelerates grokking MORE under high misalignment (compound/synergy); "
                "~0 means additive (no compounding); <0 means Muon helps more when already aligned.",
    )
    (OUT / "SUMMARY.json").write_text(json.dumps(summary, indent=1))
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=1))
    print("wrote", OUT / "SUMMARY.json")


if __name__ == "__main__":
    main()
