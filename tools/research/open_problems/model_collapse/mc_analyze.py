"""Analyze MC.json: knife-edge at zero real data, (N*gamma)^-1/2 scaling, accumulation bounded."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
D = json.load(open(OUT / "MC.json"))
C = D["cells"]; G = D["meta"]["G"]; N = D["meta"]["N"]
rng = np.random.default_rng(0)
res = {}


def ci(x, B=10000):
    x = np.asarray(x); bs = rng.choice(x, (B, len(x))).mean(1)
    return float(x.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def rising(cell):
    """Is W2 still rising at the end (no steady state = collapsing)? compare gens 150 vs 300."""
    w = np.asarray(cell["w2_mean"])
    return float(w[-1] - w[len(w)//2])


# knife-edge: steady-state error vs gamma
GAMMAS = [0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]
res["knife_edge"] = {}
for g in GAMMAS:
    c = C[f"fixed_frac|g={g}"]
    m, cci = ci(c["w2_final"])
    res["knife_edge"][g] = {"w2_final": m, "ci": cci, "sd_final": float(np.mean(c["sd_final"])),
                            "still_rising_g150_to_300": rising(c)}

res["replace"] = {"w2_final": ci(C["replace"]["w2_final"])[0],
                  "sd_final": float(np.mean(C["replace"]["sd_final"])),
                  "still_rising_g150_to_300": rising(C["replace"]),
                  "note": "no steady state: variance -> 0, W2 keeps growing"}

# accumulation bounded (not just delayed)
res["accumulation"] = {
    "accum_gerst": {"w2_final": ci(C["accum_gerst"]["w2_final"])[0], "rising": rising(C["accum_gerst"])},
    "accum_real|g=0.1": {"w2_final": ci(C["accum_real|g=0.1"]["w2_final"])[0], "rising": rising(C["accum_real|g=0.1"])},
    "accum_real|g=0.25": {"w2_final": ci(C["accum_real|g=0.25"]["w2_final"])[0], "rising": rising(C["accum_real|g=0.25"])},
}

# scaling: w2_steady ~ (N*gamma)^beta
pts = []
for key, c in C.items():
    if key.startswith("scale|"):
        Ng = c["n"] * c["gamma"]; pts.append((Ng, c["w2_steady"], key))
pts.sort()
x = np.log([p[0] for p in pts]); y = np.log([p[1] for p in pts])
beta, b0 = np.polyfit(x, y, 1)
# bootstrap slope over the points
bs = []
for _ in range(5000):
    idx = rng.integers(0, len(x), len(x))
    bs.append(np.polyfit(x[idx], y[idx], 1)[0])
res["scaling"] = {"loglog_slope_beta": float(beta), "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                  "prefactor_exp": float(np.exp(b0)), "note": "W2_steady ~ (N*gamma)^beta; -0.5 = 1/sqrt(real samples per gen)",
                  "points": [{"N_gamma": p[0], "w2_steady": p[1], "cell": p[2]} for p in pts]}

(OUT / "MC_ANALYSIS.json").write_text(json.dumps(res, indent=1))

print("== KNIFE-EDGE: steady-state error vs fresh-real fraction gamma ==")
print(f"  {'gamma':>7} {'w2_final':>9} {'95% CI':>20} {'sd_final':>9} {'still_rising':>13}")
for g in GAMMAS:
    e = res["knife_edge"][g]
    print(f"  {g:>7} {e['w2_final']:>9.3f} [{e['ci'][0]:.3f},{e['ci'][1]:.3f}]   {e['sd_final']:>9.3f} {e['still_rising_g150_to_300']:>+13.4f}")
r = res["replace"]; print(f"  REPLACE (g=0 pure): w2={r['w2_final']:.3f} sd={r['sd_final']:.3f} still_rising={r['still_rising_g150_to_300']:+.4f}")
print("== ACCUMULATION (bounded, not just delayed) ==")
for k, v in res["accumulation"].items():
    print(f"  {k}: w2_final={v['w2_final']:.3f}  still_rising={v['rising']:+.4f}")
print("== SCALING: W2_steady ~ (N*gamma)^beta ==")
print(f"  beta = {beta:.3f}  CI[{np.percentile(bs,2.5):.3f},{np.percentile(bs,97.5):.3f}]  (-0.5 = 1/sqrt(N*gamma))")
print(f"\nwrote {OUT/'MC_ANALYSIS.json'}")
