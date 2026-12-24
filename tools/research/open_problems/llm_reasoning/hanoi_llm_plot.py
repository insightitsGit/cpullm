#!/usr/bin/env python3
"""Figure for the Discovery #7 real-LLM Tower-of-Hanoi test (gpt-4o-mini)."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/user/cpullm/output/open_problems/llm_reasoning"
ans = json.load(open(os.path.join(OUT, "HANOI_LLM.json")))       # answer-only
cot = json.load(open(os.path.join(OUT, "HANOI_LLM_COT.json")))   # chain-of-thought
BLUE="#0072B2"; VERM="#D55E00"; GREEN="#009E73"; ORANGE="#E69F00"; GREY="#999999"; PURP="#CC79A7"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})

def series(data, d, key):
    rows = sorted([r for r in data["budget_sweep"] if r["d"] == d], key=lambda r: r["max_tokens"])
    return np.array([r["max_tokens"] for r in rows]), np.array([r[key] for r in rows], float)

fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16.5, 5.0))
fig.suptitle("Real-LLM test (gpt-4o-mini, Tower of Hanoi): the same model is budget-elastic in one mode and "
             "budget-invariant in another \u2014 exactly the diagnostic", fontsize=12.0, y=1.02)

# ---- Panel A: accuracy vs budget ------------------------------------------
x, y = series(cot, 3, "acc");   axA.plot(x, y, "-o", color=BLUE, lw=2.4, ms=6, label="CoT, d=3 (reasoning truncates)")
x4,y4 = series(cot, 4, "acc");  axA.plot(x4, y4, "-o", color=PURP, lw=1.6, ms=4, label="CoT, d=4")
xa,ya = series(ans, 4, "acc");  axA.plot(xa, ya, "-s", color=GREY, lw=2.4, ms=6, label="answer-only, d=4 (competence-bound)")
xa3,ya3 = series(ans, 3, "acc");axA.plot(xa3, ya3, "--", color=GREEN, lw=1.6, label="answer-only, d=3 (fits any budget)")
axA.set_xscale("log", base=2); axA.set_xticks([128,256,512,1024,2048]); axA.set_xticklabels([128,256,512,1024,2048])
axA.xaxis.set_minor_locator(plt.NullLocator())
axA.set_xlabel("output budget  (max_tokens)"); axA.set_ylabel("exact-solve accuracy")
axA.set_title("A. The collapse MOVES with budget only when\ntokens bind (CoT d=3: 0\u2192100%)", fontsize=11)
axA.annotate("rescued by\nmore tokens", xy=(512, 1.0), xytext=(600, 0.62), fontsize=9, color=BLUE,
             arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.2))
axA.text(900, 0.04, "no rescue: failure is\ncompetence, not budget", color=GREY, fontsize=8.5)
axA.set_ylim(-0.05, 1.08); axA.legend(frameon=False, fontsize=8.2, loc="center right")

# ---- Panel B: truncation rate vs budget (the mechanism) -------------------
for d, c, lab in [(3, BLUE, "CoT d=3"), (4, PURP, "CoT d=4"), (5, VERM, "CoT d=5")]:
    x, t = series(cot, d, "trunc_rate"); axB.plot(x, t, "-o", color=c, lw=2.0, ms=5, label=lab)
xa, ta = series(ans, 4, "trunc_rate"); axB.plot(xa, ta, "--s", color=GREY, lw=2.0, ms=5, label="answer-only d=4")
axB.set_xscale("log", base=2); axB.set_xticks([128,256,512,1024,2048]); axB.set_xticklabels([128,256,512,1024,2048])
axB.xaxis.set_minor_locator(plt.NullLocator())
axB.set_xlabel("output budget  (max_tokens)"); axB.set_ylabel("fraction of answers truncated")
axB.set_title("B. The mechanism: budget-bound failures are\ntruncations that vanish with more tokens", fontsize=11)
axB.text(150, 0.06, "answer-only d=4 never truncates\n\u2192 its collapse is not budget-driven", color=GREY, fontsize=8.3)
axB.set_ylim(-0.05, 1.08); axB.legend(frameon=False, fontsize=8.5, loc="upper right")

# ---- Panel C: perturbation axis -------------------------------------------
pm = {(r["d"], r["condition"]): r["acc"] for r in cot["perturb"]}
d3 = [pm.get((3, "standard A/B/C"), np.nan), pm.get((3, "relabeled+reworded"), np.nan)]
axC.bar([0, 1], d3, color=[GREEN, ORANGE], width=0.6)
for i, v in enumerate(d3):
    axC.text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=11)
axC.set_xticks([0, 1]); axC.set_xticklabels(["standard\npegs A/B/C", "relabeled +\nreworded"])
axC.set_ylabel("exact-solve accuracy (CoT, d=3)")
axC.set_title("C. Perturbation axis: surface relabeling\ndrops accuracy (100%\u219280%)", fontsize=11)
axC.set_ylim(0, 1.1)

fig.tight_layout(rect=[0, 0, 1, 0.98])
fig.savefig(os.path.join(OUT, "fig_hanoi_llm.png"), bbox_inches="tight", dpi=140)
print("wrote", os.path.join(OUT, "fig_hanoi_llm.png"))
