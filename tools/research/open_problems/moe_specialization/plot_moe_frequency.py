"""Contrast figure for the frequency falsification: routing responds to cue SEPARATION (left, steep)
but NOT to cue FREQUENCY (right, flat) — narrowing 'salience-greedy' to 'separation/identifiability'."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("/home/user/cpullm/output/open_problems/moe_specialization")
tf = json.load(open(OUT / "MOE_TRANSFORMER_RESULT.json"))
fr = json.load(open(OUT / "MOE_FREQUENCY_RESULT.json"))
fig, ax = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)

# left: separation sweep (transformer, content mode) -- steep
sw = tf["content"]["salience_sweep"]; sgs = sorted(sw, key=float)
x = [float(s) for s in sgs]
gp = [sw[s]["geom_pref"]["mean"] for s in sgs]
lo = [sw[s]["geom_pref"]["ci95"][0] for s in sgs]; hi = [sw[s]["geom_pref"]["ci95"][1] for s in sgs]
ax[0].errorbar(x, gp, yerr=[np.array(gp)-np.array(lo), np.array(hi)-np.array(gp)],
               fmt="-o", color="#7c3aed", lw=2, capsize=4, ms=6)
ax[0].axhline(0, c="k", lw=1); ax[0].set_xscale("log", base=2); ax[0].set_xticks(x); ax[0].set_xticklabels(x)
ax[0].set_xlabel("geometry cue SEPARATION  sep_g  (domain sep = 1.0)")
ax[0].set_ylabel("geometry preference\nMI(expert;geometry) \u2212 MI(expert;domain)")
ax[0].set_title("Separation MOVES routing\n(pref climbs \u22120.11 \u2192 +0.12)", fontsize=10)
ax[0].grid(alpha=0.25)

# right: frequency sweep -- flat
sw2 = fr["frequency_sweep"]; fgs = sorted(sw2, key=float)
xf = [float(s) for s in fgs]
gpf = [sw2[s]["geom_pref"]["mean"] for s in fgs]
lof = [sw2[s]["geom_pref"]["ci95"][0] for s in fgs]; hif = [sw2[s]["geom_pref"]["ci95"][1] for s in fgs]
ax[1].errorbar(xf, gpf, yerr=[np.array(gpf)-np.array(lof), np.array(hif)-np.array(gpf)],
               fmt="-o", color="#0891b2", lw=2, capsize=4, ms=6)
ax[1].axhline(0, c="k", lw=1)
ax[1].axvline(0.5, ls=":", c="gray"); ax[1].text(0.52, 0.08, "domain\nfrequency", fontsize=8, color="gray")
ax[1].set_xlabel("geometry cue FREQUENCY  f_g  (separation matched; domain freq = 0.5)")
ax[1].set_title("Frequency does NOT move routing\n(flat once geometry is present)", fontsize=10)
ax[1].grid(alpha=0.25)

fig.suptitle("The mechanism is cue separation/identifiability, not statistical dominance: making the "
             "useless geometry cue more FREQUENT (right) does not capture routing, but making it more "
             "SEPARATED (left) does", fontsize=10, y=1.03)
fig.tight_layout()
fig.savefig(OUT / "fig_moe_frequency.png", dpi=130, bbox_inches="tight")
print("wrote", OUT / "fig_moe_frequency.png")
