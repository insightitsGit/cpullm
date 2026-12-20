"""Interaction analysis across all robustness conditions. For each condition compute,
paired by seed, the 2x2 awareness x rewiring interaction at the strong corner on the
additive scale (and log scale), with bootstrap CIs. Negative interaction on burden =>
SYNERGY. Writes EPI_ROBUST_ANALYSIS.json."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "epidemic_interaction"
D = json.load(open(OUT / "EPI_ROBUST.json"))
rng = np.random.default_rng(0)


def boot_ci(v, nb=10000):
    v = np.asarray(v, float)
    bs = np.array([rng.choice(v, len(v), replace=True).mean() for _ in range(nb)])
    return float(v.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def analyze(cond):
    rows = cond["results"]; meta = cond["meta"]
    A = meta["alphas"]; W = meta["ws"]; S = meta["seeds"]
    a_hi, w_hi = A[-1], W[-1]

    def bs(al, w):
        d = {r["seed"]: r["y"] for r in rows if r["alpha"] == al and r["w"] == w}
        return np.array([d[s] for s in S])

    base, aw, rw, both = bs(0, 0), bs(a_hi, 0), bs(0, w_hi), bs(a_hi, w_hi)
    # additive 2x2 interaction on burden: [both-aw]-[rw-base]; negative => synergy
    inter = (both - aw) - (rw - base)
    im, il, ih = boot_ci(inter)
    # protection reductions
    red_aw, red_rw, red_both = base - aw, base - rw, base - both
    excess = red_both - (red_aw + red_rw)
    em, el, eh = boot_ci(excess)
    # log-scale interaction (guard zeros)
    eps = 1e-6
    li = (np.log(both + eps) - np.log(aw + eps)) - (np.log(rw + eps) - np.log(base + eps))
    lm, ll, lh = boot_ci(li)
    floor_hit = bool(np.mean(both) < 1e-3)   # strong corner extinguished -> additive scale censored
    return dict(
        outcome=meta["outcome"], net=meta["net"], dyn=meta["dyn"], N=meta["N"], beta=meta["beta"],
        baseline=float(base.mean()),
        reduction_awareness=float(red_aw.mean()), reduction_rewiring=float(red_rw.mean()),
        additive_prediction=float((red_aw + red_rw).mean()), reduction_both=float(red_both.mean()),
        excess_synergy=em, excess_ci=[el, eh],
        interaction_additive=im, interaction_additive_ci=[il, ih],
        interaction_log=lm, interaction_log_ci=[ll, lh],
        synergy_additive=bool(ih < 0), synergy_log=bool(lh < 0),
        strong_corner_extinguished=floor_hit,
    )


res = {name: analyze(cond) for name, cond in D.items()}

# verdict
n_syn = sum(1 for v in res.values() if v["synergy_additive"] or v["synergy_log"])
verdict = (f"Synergy (super-additive suppression) holds in {n_syn}/{len(res)} robustness "
           "conditions spanning Erdos-Renyi and Barabasi-Albert topologies, SIS and SIR "
           "dynamics, and N=1500/3000.")
out = dict(verdict=verdict, conditions=res)
json.dump(out, open(OUT / "EPI_ROBUST_ANALYSIS.json", "w"), indent=1)

print(verdict, "\n")
hdr = f"{'condition':16} {'outcome':20} {'base':>6} {'aw':>6} {'rw':>6} {'add':>6} {'both':>6} {'excess':>8} {'intCI(add)':>22} {'syn'}"
print(hdr); print("-" * len(hdr))
for name, v in res.items():
    syn = "YES" if (v["synergy_additive"] or v["synergy_log"]) else "no"
    ext = " [floor]" if v["strong_corner_extinguished"] else ""
    print(f"{name:16} {v['outcome']:20} {v['baseline']:6.3f} {v['reduction_awareness']:6.3f} "
          f"{v['reduction_rewiring']:6.3f} {v['additive_prediction']:6.3f} {v['reduction_both']:6.3f} "
          f"{v['excess_synergy']:+8.3f} [{v['interaction_additive_ci'][0]:+.3f},{v['interaction_additive_ci'][1]:+.3f}] {syn}{ext}")
