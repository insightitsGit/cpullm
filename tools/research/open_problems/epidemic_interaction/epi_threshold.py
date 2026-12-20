"""Threshold-scale test: locate the critical transmission rate beta_c for each of the four
corner cells (none / awareness / rewiring / both) by sweeping beta, on ER-SIS.

Mechanistic prediction to check: prevalence-driven awareness (beta*(1-alpha*rho)) vanishes as
rho->0, so it should NOT shift the invasion threshold beta_c; rewiring changes contact
structure even at low prevalence, so it SHOULD raise beta_c. If so, the synergy seen on the
burden scale is a SIZE effect, not a threshold effect -- which localizes (and honestly bounds)
the claim. Writes EPI_THRESHOLD.json."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import importlib.util as u

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "epidemic_interaction"
spec = u.spec_from_file_location("r", str(Path(__file__).parent / "epi_robust.py"))
R = u.module_from_spec(spec); spec.loader.exec_module(R)

N, K = 1500, 10
A_HI, W_HI = 0.8, 0.25
BETAS = [0.004, 0.006, 0.008, 0.010, 0.012, 0.014, 0.017, 0.020, 0.024, 0.028, 0.034, 0.040]
SEEDS = list(range(6))
CUT = 0.02          # persistence cutoff on stationary prevalence
CORNERS = {"none": (0.0, 0.0), "awareness": (A_HI, 0.0),
           "rewiring": (0.0, W_HI), "both": (A_HI, W_HI)}


def beta_c(alpha, w):
    """Smallest beta with mean stationary prevalence > CUT (linear-interpolated)."""
    xs, ys = [], []
    for b in BETAS:
        vals = [R.run_cell("ER", "SIS", N, K, b, 1400, 1100, alpha, w, s) for s in SEEDS]
        xs.append(b); ys.append(float(np.mean(vals)))
    xs, ys = np.array(xs), np.array(ys)
    above = np.where(ys > CUT)[0]
    if above.size == 0:
        return float("nan"), xs.tolist(), ys.tolist()
    i = above[0]
    if i == 0:
        return float(xs[0]), xs.tolist(), ys.tolist()
    # interpolate crossing between i-1 and i
    x0, x1, y0, y1 = xs[i - 1], xs[i], ys[i - 1], ys[i]
    bc = x0 + (CUT - y0) * (x1 - x0) / (y1 - y0 + 1e-12)
    return float(bc), xs.tolist(), ys.tolist()


def main():
    out = {}
    for name, (a, w) in CORNERS.items():
        bc, xs, ys = beta_c(a, w)
        out[name] = dict(alpha=a, w=w, beta_c=bc, betas=xs, prevalence=ys)
        print(f"{name:10} beta_c={bc:.4f}")
    bc = {k: out[k]["beta_c"] for k in CORNERS}
    # threshold-scale interaction: does 'both' raise beta_c super-additively?
    d_aw = bc["awareness"] - bc["none"]
    d_rw = bc["rewiring"] - bc["none"]
    d_both = bc["both"] - bc["none"]
    out["threshold_interaction"] = dict(
        shift_awareness=d_aw, shift_rewiring=d_rw, additive_prediction=d_aw + d_rw,
        shift_both=d_both, excess=d_both - (d_aw + d_rw),
        note=("If shift_awareness ~ 0 while shift_rewiring > 0 and shift_both ~ shift_rewiring, "
              "awareness does not move the invasion threshold: the burden-scale synergy is a "
              "SIZE effect, not a threshold effect."))
    json.dump(out, open(OUT / "EPI_THRESHOLD.json", "w"), indent=1)
    print("\nthreshold shifts vs none:  aware=%.4f  rewire=%.4f  both=%.4f (add pred %.4f)"
          % (d_aw, d_rw, d_both, d_aw + d_rw))
    print("wrote", OUT / "EPI_THRESHOLD.json")


if __name__ == "__main__":
    main()
