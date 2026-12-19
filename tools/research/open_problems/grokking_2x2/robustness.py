"""Robustness checks for the optimizer x misalignment interaction in grokking.

Threats to validity addressed:
  (A) Hyperparameter confound: is AdamW's steep misalignment-sensitivity just a
      weight-decay-2.0 artifact? Sweep AdamW wd in {0.5,1.0,2.0} x frac {0.3,0.5}.
  (A2) Matched weight decay: compare AdamW vs Muon at the SAME wd=0.5 (removes the
      wd confound; lr still per-optimizer, which is expected).
  (B) Single-modulus fluke: repeat the core 2x2 at p=97.

For each (opt, wd, p) we report grok_step at each misalignment level and the
misalignment slowdown ratio R = grok(frac=0.3) / grok(frac=0.5). The interaction
claim = AdamW's R is substantially larger than Muon's R, and this should persist
across wd settings, at matched wd, and at p=97.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grok_run import run  # noqa: E402

OUT = Path(__file__).resolve().parents[4] / "output" / "open_problems" / "grokking_2x2"
SEEDS = [0, 1]
STEPS = 40000
LR = {"adamw": 1e-3, "muon": 3e-2}


def cellmean(opt, frac, p, wd):
    vals = []
    for sd in SEEDS:
        r = run(opt, frac, sd, p=p, wd=wd, lr=LR[opt], steps=STEPS)
        vals.append(r["grok_step"])
        print(f"   {opt} p={p} wd={wd} frac={frac} seed={sd}: grok={r['grok_step']} "
              f"final_test={r['final_test_acc']:.3f}", flush=True)
    grok = [v for v in vals if v is not None]
    return (mean(grok) if grok else None), sum(1 for v in vals if v is None)


def ratio(a, b):
    return None if (a is None or b is None or b == 0) else round(a / b, 2)


def main():
    conds = []
    # (A) AdamW wd sweep at p=71
    for wd in (0.5, 1.0, 2.0):
        conds.append(("adamw", 71, wd))
    # Muon reference at its wd (matched-wd partner is adamw wd=0.5)
    conds.append(("muon", 71, 0.5))
    # (B) modulus check at p=97
    conds.append(("adamw", 97, 2.0))
    conds.append(("muon", 97, 0.5))

    results = {}
    for opt, p, wd in conds:
        print(f"=== {opt} p={p} wd={wd} ===", flush=True)
        g03, c03 = cellmean(opt, 0.3, p, wd)
        g05, c05 = cellmean(opt, 0.5, p, wd)
        results[f"{opt}|p{p}|wd{wd}"] = dict(
            grok_frac0_3=g03, grok_frac0_5=g05, nongrok=(c03 + c05),
            misalignment_ratio=ratio(g03, g05))
        (OUT / "ROBUSTNESS.json").write_text(json.dumps(results, indent=1))

    print("\n=== ROBUSTNESS SUMMARY (misalignment slowdown ratio R = grok0.3/grok0.5) ===")
    for k, v in results.items():
        print(f"  {k}:  grok0.3={v['grok_frac0_3']}  grok0.5={v['grok_frac0_5']}  "
              f"R={v['misalignment_ratio']}  (nongrok={v['nongrok']})")
    print("wrote", OUT / "ROBUSTNESS.json")


if __name__ == "__main__":
    main()
