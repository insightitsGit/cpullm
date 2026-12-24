#!/usr/bin/env python3
"""Figure for Discovery #8 — emergent abilities: real or a metric mirage?"""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/emergent_abilities"
S = json.load(open(os.path.join(OUT, "EMERGENCE.json")))
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16.5, 5.0))
fig.suptitle("Discovery #8: an 'emergent' jump is under-identified \u2014 two measurements separate a metric mirage "
             "from a genuine phase transition", fontsize=12.0, y=1.02)

# ---- Panel A: the classic picture + the threshold shift ----
cv = S["curves"]; x = np.array(cv["x"])
cols = {1: "#9ecae1", 5: "#4292c6", 20: BLUE, 50: "#08306b"}
for k in [1,5,20,50]:
    axA.plot(x, cv["em"][str(k)], color=cols[k], lw=2.0, label=f"exact-match, k={k} steps")
if "20" in cv.get("bands", {}):
    b = cv["bands"]["20"]; axA.fill_between(x, b["lo"], b["hi"], color=BLUE, alpha=0.15)
axA.plot(x, cv["smooth_metric"], color=VERM, lw=2.4, ls="--", label="smooth metric (per-step)")
axA.set_xlabel("log-compute  x  (scale)"); axA.set_ylabel("accuracy")
axA.set_title("A. A smooth capability looks 'emergent' under\nexact-match \u2014 and the jump shifts right with k", fontsize=11)
axA.annotate("apparent threshold\nshifts later for\nlonger tasks", xy=(3.3, 0.5), xytext=(3.4, 0.15),
             fontsize=8.5, color=GREY, arrowprops=dict(arrowstyle="->", color=GREY, lw=1.0))
axA.legend(frameon=False, fontsize=8.2, loc="upper left"); axA.set_ylim(-0.03, 1.05)

# ---- Panel B: threshold vs k (headline diagnostic) ----
t = S["threshold_vs_k"]; k = np.array(t["k"], float)
axB.plot(k, t["mirage_thr"], "-o", color=BLUE, lw=2.3, ms=5, label="smooth capability (mirage)")
axB.plot(k, t["mirage_thr_closed"], ":", color=BLUE, lw=1.4, label="closed form  x\u2096 = x\u2080 + w\u00b7logit(0.5^{1/k})")
axB.plot(k, t["real_thr"], "-s", color=GREEN, lw=2.3, ms=5, label="genuine transition (real)")
axB.set_xscale("log")
axB.set_xlabel("task length  k  (serial steps for exact-match)")
axB.set_ylabel("apparent emergence threshold  x\u2096")
axB.set_title("B. Does the threshold move with task length?\nmirage: yes (~ln k)   genuine: ~fixed", fontsize=11)
axB.text(1.2, 3.4, f"shift over k=1\u219280:\nmirage {t['shift_mirage']:.1f}  vs  genuine {t['shift_real']:.1f}\n"
         f"({t['shift_mirage']/max(t['shift_real'],1e-9):.0f}\u00d7 \u2014 measures the\nunderlying width)",
         fontsize=8.3, color="#333", bbox=dict(boxstyle="round", fc="#f6f7f9", ec="#ccc"))
axB.legend(frameon=False, fontsize=8.0, loc="lower right")

# ---- Panel C: metric-swap test ----
sw = S["metric_swap"]
groups = ["smooth_GT", "true_transition_GT"]; labels = ["smooth capability\n(mirage)", "genuine transition\n(real)"]
em = [sw[g]["exact_match"] for g in groups]; sm = [sw[g]["smooth_metric"] for g in groups]
xx = np.arange(2); wd = 0.36
axC.bar(xx-wd/2, em, wd, color=GREY, label="exact-match metric")
axC.bar(xx+wd/2, sm, wd, color=ORANGE, label="smooth metric")
for i,(e,s) in enumerate(zip(em,sm)):
    axC.text(i-wd/2, e+0.03, f"{e:.2f}", ha="center", fontsize=9)
    axC.text(i+wd/2, s+0.03, f"{s:.2f}", ha="center", fontsize=9)
axC.axhline(S["smooth_metric_sharpness"]["smooth_metric_mirage"], color=GREY, ls=":", lw=0.8)
axC.set_xticks(xx); axC.set_xticklabels(labels)
axC.set_ylabel("curve sharpness (max slope)")
axC.set_title("C. Does the jump survive a smooth metric?\nmirage: flattens   genuine: stays sharp", fontsize=11)
axC.legend(frameon=False, fontsize=8.5, loc="upper center")

fig.tight_layout(rect=[0,0,1,0.98])
fig.savefig(os.path.join(OUT,"fig_emergence.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT,"fig_emergence.png"))
