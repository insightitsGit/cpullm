"""Empirical knife-edge figure (VAE/MNIST). Three panels:
A. mode entropy vs generation for each data regime (band = +/-1 sd over seeds);
B. number of surviving digit modes vs generation;
C. final-generation digit-class distribution (replacement collapses onto a single digit).
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "model_collapse"
R = json.load(open(OUT / "VAE_COLLAPSE.json"))
runs, meta = R["runs"], R["meta"]
BLUE, VERM, GREEN, ORANGE, GREY, PURPLE = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#999999", "#CC79A7"
LN10 = meta["max_entropy"]
GEN = meta["GEN"]
gens = np.arange(GEN)

STYLE = {
    "replace":        (VERM,   "replace (γ = 0)"),
    "fixed_frac|g=0.02": (ORANGE, "γ = 0.02 real"),
    "fixed_frac|g=0.1":  (BLUE,   "γ = 0.10 real"),
    "accumulate":     (GREEN,  "accumulate"),
}


def arr(key, field):
    return np.array([[g[field] for g in st] for st in runs[key]], float)  # (seeds, GEN)


fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.5, 4.4))

# Panel A: entropy trajectories
for key, (col, lab) in STYLE.items():
    if key not in runs:
        continue
    e = arr(key, "entropy"); m, s = e.mean(0), e.std(0)
    ax1.plot(gens, m, "o-", color=col, lw=2.2, ms=5, label=lab)
    ax1.fill_between(gens, m - s, m + s, color=col, alpha=0.15)
ax1.axhline(LN10, color=GREY, ls=":", lw=1.4)
ax1.text(GEN - 1, LN10 - 0.07, "all 10 digits (ln 10)", ha="right", va="top", fontsize=8, color=GREY)
ax1.set_xlabel("generation (retrained on own output)")
ax1.set_ylabel("digit-mode entropy  (nats)")
ax1.set_title("A. Replacement AND a tiny real\nfraction (2%) lose the digit modes")
ax1.legend(frameon=False, fontsize=8.5, loc="lower left")
ax1.grid(alpha=0.25); ax1.set_ylim(-0.1, LN10 + 0.15)

# Panel B: surviving modes
for key, (col, lab) in STYLE.items():
    if key not in runs:
        continue
    n = arr(key, "n_modes"); m = n.mean(0)
    ax2.plot(gens, m, "o-", color=col, lw=2.2, ms=5, label=lab)
ax2.set_xlabel("generation")
ax2.set_ylabel("surviving digit modes  (of 10)")
ax2.set_title("B. A sufficient real fraction (≥10%)\nor accumulation holds the modes")
ax2.grid(alpha=0.25); ax2.set_ylim(0, 10.5)
ax2.legend(frameon=False, fontsize=8.5, loc="lower left")

# Panel C: final-generation class distribution (mean over seeds)
def final_dist(key):
    d = np.array([st[-1]["dist"] for st in runs[key]], float)  # (seeds, 10)
    return d.mean(0)

keys_c = [k for k in ["replace", "fixed_frac|g=0.1", "accumulate"] if k in runs]
w = 0.26
for i, key in enumerate(keys_c):
    col, lab = STYLE[key]
    ax3.bar(np.arange(10) + (i - 1) * w, final_dist(key), width=w, color=col, label=lab)
ax3.set_xlabel("digit class")
ax3.set_ylabel("share of generated samples (final gen)")
ax3.set_title("C. Final-generation output:\nreplacement keeps one digit")
ax3.set_xticks(range(10))
ax3.legend(frameon=False, fontsize=8.5)
ax3.grid(alpha=0.25, axis="y")

fig.suptitle("Model collapse on a real VAE (MNIST): replacement collapses, accumulation preserves — "
             "but a tiny real fraction is not enough",
             fontsize=12.0, y=1.02)
fig.tight_layout()
fig.savefig(OUT / "fig_vae_collapse.png", dpi=150, bbox_inches="tight")
print("wrote fig_vae_collapse.png")
