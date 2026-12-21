"""Analyze the empirical VAE/MNIST collapse run: per-protocol mean trajectories with
seed-bootstrap CIs on the final-generation mode entropy, and a compact summary table.

Confirms (or refutes) the knife-edge on a real generative model:
  replace (gamma=0) should lose digit modes (entropy -> ~0, n_modes -> 1);
  any gamma>0 and accumulation should stay bounded (entropy near ln10, modes retained).
UNVERIFIED_HYPOTHESIS; not a claim about any deployed system.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
R = json.load(open(OUT / "VAE_COLLAPSE.json"))
runs, meta = R["runs"], R["meta"]
rng = np.random.default_rng(0)


def boot_ci(vals, n=5000):
    vals = np.asarray(vals, float)
    bs = [rng.choice(vals, len(vals), replace=True).mean() for _ in range(n)]
    return float(vals.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def series(key, field):
    # runs[key] : list(seeds) of list(GEN) of metric dicts
    arr = np.array([[g[field] for g in seedtraj] for seedtraj in runs[key]], float)  # (seeds, GEN)
    return arr


summary = {"meta": meta, "protocols": {}}
print(f"max entropy (ln10) = {meta['max_entropy']:.3f}\n")
print(f"{'protocol':<16} {'ent0':>6} {'entF':>6} {'entF 95% CI':>18} {'modes0':>7} {'modesF':>7} {'confF':>6}")
for key in runs:
    ent = series(key, "entropy"); nm = series(key, "n_modes"); cf = series(key, "conf")
    ent0 = ent[:, 0].mean()
    mF, loF, hiF = boot_ci(ent[:, -1])
    m0 = int(round(nm[:, 0].mean())); mF_modes = nm[:, -1].mean()
    confF = cf[:, -1].mean()
    summary["protocols"][key] = dict(
        ent0=float(ent0), entF=mF, entF_lo=loF, entF_hi=hiF,
        modes0=m0, modesF=float(mF_modes), confF=float(confF),
        ent_mean_traj=ent.mean(0).tolist(), ent_sd_traj=ent.std(0).tolist(),
        modes_mean_traj=nm.mean(0).tolist())
    print(f"{key:<16} {ent0:>6.2f} {mF:>6.2f}  [{loF:>5.2f},{hiF:>5.2f}]   {m0:>7} {mF_modes:>7.1f} {confF:>6.2f}")

# Empirical verdict. In the toy Gaussian the knife-edge sits exactly at gamma=0; a real VAE has
# genuine mode-seeking/finite-capacity bias, so we expect the effective threshold to sit ABOVE 0
# (the bias-hardening prediction). We therefore report the DIRECTION (replace collapses, accumulate
# preserves) plus where the empirical threshold falls, rather than a single "exactly-zero" boolean.
P = summary["protocols"]
collapsed = {k: v["entF"] < 0.7 for k, v in P.items()}        # entropy ~0 == collapsed to one mode
verdict = {
    "replace_collapsed": collapsed.get("replace"),
    "accumulate_preserved": not collapsed.get("accumulate", True),
    "collapsed_protocols": [k for k, c in collapsed.items() if c],
    "preserved_protocols": [k for k, c in collapsed.items() if not c],
    # direction confirmed if replacement collapses and accumulation survives
    "direction_confirmed": bool(collapsed.get("replace") and not collapsed.get("accumulate", True)),
    # does a small real fraction suffice in the real model? (toy model said yes for any gamma>0)
    "small_frac_insufficient": bool(collapsed.get("fixed_frac|g=0.02", False)),
    "adequate_frac_holds": bool("fixed_frac|g=0.1" in P and not collapsed.get("fixed_frac|g=0.1", True)),
}
summary["verdict"] = verdict
print("\nverdict:", json.dumps(verdict, indent=2))
(OUT / "VAE_COLLAPSE_ANALYSIS.json").write_text(json.dumps(summary, indent=2))
print("\nwrote VAE_COLLAPSE_ANALYSIS.json")
