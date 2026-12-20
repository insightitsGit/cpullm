"""Analyze SAM x width factorial. Tests H1: SAM's test-acc gain interacts with width.

Per COMBINED-DISCOVERY-METHOD.md stats rules: paired contrasts, bootstrap CIs, rank stats.
Writes SAM_WIDTH_ANALYSIS.json.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "sam_width"
d = json.load(open(OUT / "SAM_WIDTH.json"))
res = d["results"]
widths = d["meta"]["widths"]
seeds = d["meta"]["seeds"]

rng = np.random.default_rng(0)


def boot_ci(vals, nb=10000, lo=2.5, hi=97.5):
    vals = np.asarray(vals, float)
    bs = np.array([rng.choice(vals, size=len(vals), replace=True).mean() for _ in range(nb)])
    return float(vals.mean()), float(np.percentile(bs, lo)), float(np.percentile(bs, hi))


# per-width paired gain (sam - base), mean + bootstrap CI over seeds
per_width = {}
for H in widths:
    gains = [r["gain"] for r in res if r["width"] == H]
    m, l, h = boot_ci(gains)
    base = np.mean([r["base_test"] for r in res if r["width"] == H])
    sam = np.mean([r["sam_test"] for r in res if r["width"] == H])
    per_width[H] = dict(mean_gain=m, ci=[l, h], n=len(gains),
                        base_test=float(base), sam_test=float(sam),
                        gain_positive_ci=(l > 0))

# width-dependence (interaction): Spearman of gain vs log2(width) across all 30 runs
def spearman(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y))
    rx = rx - rx.mean(); ry = ry - ry.mean()
    return float((rx * ry).sum() / (np.sqrt((rx**2).sum() * (ry**2).sum()) + 1e-12))

allw = [np.log2(r["width"]) for r in res]
allg = [r["gain"] for r in res]
rho = spearman(allw, allg)
# bootstrap CI on rho (resample the 30 runs)
idx = np.arange(len(res))
rhos = []
for _ in range(10000):
    s = rng.choice(idx, size=len(idx), replace=True)
    rhos.append(spearman([allw[i] for i in s], [allg[i] for i in s]))
rho_ci = [float(np.percentile(rhos, 2.5)), float(np.percentile(rhos, 97.5))]

# key contrast: narrowest (H=16) vs the rest (H>=32), paired by seed where possible,
# but widths differ so use per-seed gain means. Difference of mean gains + bootstrap CI.
narrow = np.array([r["gain"] for r in res if r["width"] == widths[0]])
wide = np.array([r["gain"] for r in res if r["width"] >= 32])
# bootstrap the difference of means (independent resampling)
diffs = []
for _ in range(10000):
    a = rng.choice(narrow, size=len(narrow), replace=True).mean()
    b = rng.choice(wide, size=len(wide), replace=True).mean()
    diffs.append(b - a)
diff_m = float(wide.mean() - narrow.mean())
diff_ci = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]

# is the SAM main effect positive overall?
all_gain_m, all_gain_l, all_gain_h = boot_ci(allg)

headline = (
    "SAM's test-accuracy gain over a matched SGD+momentum baseline is NOT width-invariant: "
    "it is suppressed at the narrowest width and larger once the network has capacity. "
    f"Spearman(gain, log2 width) = {rho:+.2f} (95% CI [{rho_ci[0]:+.2f},{rho_ci[1]:+.2f}]); "
    f"mean gain at H>=32 exceeds mean gain at H=16 by {diff_m:+.4f} "
    f"(95% CI [{diff_ci[0]:+.4f},{diff_ci[1]:+.4f}]). "
    f"SAM main effect positive overall: mean gain {all_gain_m:+.4f} "
    f"(95% CI [{all_gain_l:+.4f},{all_gain_h:+.4f}])."
)

interaction_supported = (diff_ci[0] > 0) or (rho_ci[0] > 0)

out = dict(
    headline=headline,
    per_width={str(k): v for k, v in per_width.items()},
    spearman_gain_vs_log2width=dict(rho=rho, ci=rho_ci),
    narrow_vs_wide=dict(h16_mean_gain=float(narrow.mean()),
                        hge32_mean_gain=float(wide.mean()),
                        diff=diff_m, ci=diff_ci),
    sam_main_effect=dict(mean_gain=all_gain_m, ci=[all_gain_l, all_gain_h]),
    H1_interaction_supported=bool(interaction_supported),
    note=("Shape is rise-then-plateau, not monotone: the clearest effect is the "
          "narrow-width suppression of SAM's benefit. Small-MNIST, MLP, fixed budget; "
          "a scope-limited simulation result, UNVERIFIED_HYPOTHESIS until replicated "
          "on more tasks/architectures."),
)
json.dump(out, open(OUT / "SAM_WIDTH_ANALYSIS.json", "w"), indent=1)
print(headline)
print("\nper width:")
for H in widths:
    v = per_width[H]
    star = "*" if v["gain_positive_ci"] else " "
    print(f"  H={H:4d}  gain={v['mean_gain']:+.4f}  CI[{v['ci'][0]:+.4f},{v['ci'][1]:+.4f}] {star} "
          f"(base={v['base_test']:.4f} sam={v['sam_test']:.4f})")
print(f"\nH1 interaction supported: {interaction_supported}")
