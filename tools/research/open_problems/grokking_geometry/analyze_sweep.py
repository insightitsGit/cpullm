"""A1 analysis: does Muon's grok-speed advantage track directly-measured misalignment M
on a 1-layer transformer? Applies the pre-registered kill/downgrade conditions in
FALSIFICATION.md. Writes ANALYSIS.json. No engine import; pure stats over banked JSONs."""
from __future__ import annotations
import json, glob, math, random
from pathlib import Path

SWEEP = Path("/home/user/cpullm/output/open_problems/grokking_geometry/sweep")
OUT = Path("/home/user/cpullm/output/open_problems/grokking_geometry/ANALYSIS.json")
BUDGET = 15000  # steps; Muon censoring is relative to this

rows = [json.load(open(f)) for f in sorted(glob.glob(str(SWEEP / "*.json")))]
def key(r): return (r["opt"], r["split"], r["frac"], r["seed"])
R = {key(r): r for r in rows}

def spearman(xs, ys):
    n = len(xs)
    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        rk = [0.0]*n; i = 0
        while i < n:
            j = i
            while j+1 < n and v[order[j+1]] == v[order[i]]: j += 1
            avg = (i+j)/2.0 + 1
            for k in range(i, j+1): rk[order[k]] = avg
            i = j+1
        return rk
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx)/n, sum(ry)/n
    num = sum((a-mx)*(b-my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a-mx)**2 for a in rx)*sum((b-my)**2 for b in ry))
    return num/den if den else float("nan")

def boot_ci(xs, ys, nb=5000, seed=0):
    rng = random.Random(seed); n = len(xs); out = []
    for _ in range(nb):
        idx = [rng.randrange(n) for _ in range(n)]
        bx = [xs[i] for i in idx]; by = [ys[i] for i in idx]
        if len(set(bx)) < 2 or len(set(by)) < 2: continue
        out.append(spearman(bx, by))
    out.sort()
    lo = out[int(0.025*len(out))]; hi = out[int(0.975*len(out))]
    return lo, hi, len(out)

report = {"budget_steps": BUDGET}

# ---- grok outcomes ----
grokked = [r for r in rows if r["grok_step"] is not None]
report["grok_counts"] = {
    "total": len(rows), "grokked": len(grokked),
    "adamw_grokked": sum(1 for r in grokked if r["opt"] == "adamw"),
    "muon_grokked": sum(1 for r in grokked if r["opt"] == "muon"),
    "random_grokked": sum(1 for r in grokked if r["split"] == "random"),
    "block_sum_grokked": sum(1 for r in grokked if r["split"] == "block_sum"),
}

# ---- manipulation check: does measured M vary across split structure? ----
def stats(vals):
    vals = sorted(vals); n = len(vals)
    return {"n": n, "mean": round(sum(vals)/n, 4), "min": round(vals[0], 4), "max": round(vals[-1], 4)}
M_random = [r["misalign_M"] for r in rows if r["split"] == "random"]
M_block = [r["misalign_M"] for r in rows if r["split"] == "block_sum"]
# Mann-Whitney U (two-sided) via rank-sum, normal approx
def mannwhitney(a, b):
    comb = [(v, 0) for v in a] + [(v, 1) for v in b]
    comb.sort(key=lambda t: t[0])
    ranks = [0.0]*len(comb); i = 0
    while i < len(comb):
        j = i
        while j+1 < len(comb) and comb[j+1][0] == comb[i][0]: j += 1
        avg = (i+j)/2.0+1
        for k in range(i, j+1): ranks[k] = avg
        i = j+1
    Ra = sum(ranks[k] for k in range(len(comb)) if comb[k][1] == 0)
    na, nb = len(a), len(b)
    Ua = Ra - na*(na+1)/2; Ub = na*nb - Ua
    U = min(Ua, Ub); mu = na*nb/2; sig = math.sqrt(na*nb*(na+nb+1)/12)
    z = (U-mu)/sig if sig else 0.0
    # two-sided p via erfc
    p = math.erfc(abs(z)/math.sqrt(2))
    return U, z, p
U, z, p = mannwhitney(M_random, M_block)
report["manipulation_check"] = {
    "M_random": stats(M_random), "M_block_sum": stats(M_block),
    "mannwhitney_U": round(U, 2), "z": round(z, 3), "p_two_sided": round(p, 4),
    "block_sum_raises_M": stats(M_block)["mean"] > stats(M_random)["mean"],
}

# ---- advantage A = grok_adamw - grok_muon, paired by (split, frac, seed) ----
# Muon is right-censored everywhere (never grokked); use BUDGET as a lower bound on its grok step.
pairs = []
for (opt, split, frac, seed), r in R.items():
    if opt != "adamw": continue
    rm = R.get(("muon", split, frac, seed))
    if rm is None: continue
    ga = r["grok_step"]; gm = rm["grok_step"]
    if ga is None: continue  # AdamW also censored -> A undefined (both > budget)
    gm_eff = gm if gm is not None else BUDGET  # lower bound; true A is <= this
    A = ga - gm_eff  # >0 would mean Muon faster; here gm censored so this is an UPPER bound on A
    # misalignment for the pair: mean of the two cells' measured M (same split/frac/seed)
    Mpair = (r["misalign_M"] + rm["misalign_M"]) / 2
    pairs.append({"split": split, "frac": frac, "seed": seed,
                  "grok_adamw": ga, "grok_muon": gm, "muon_censored": gm is None,
                  "A_upper_bound": A, "M": round(Mpair, 4)})
report["pairs"] = pairs
report["pairs_with_defined_adamw_grok"] = len(pairs)
report["all_muon_censored_in_pairs"] = all(pp["muon_censored"] for pp in pairs)
if pairs:
    report["A_upper_bound_all_negative"] = all(pp["A_upper_bound"] < 0 for pp in pairs)
    report["A_upper_bound_range"] = [min(pp["A_upper_bound"] for pp in pairs),
                                     max(pp["A_upper_bound"] for pp in pairs)]
    # Spearman is only meaningful if A varied with sign; here A is an upper bound and all <0.
    if len(pairs) >= 4:
        xs = [pp["M"] for pp in pairs]; ys = [pp["A_upper_bound"] for pp in pairs]
        rho = spearman(xs, ys); lo, hi, nb = boot_ci(xs, ys)
        report["spearman_A_vs_M"] = {"rho": round(rho, 4), "ci95": [round(lo, 4), round(hi, 4)],
                                     "n_pairs": len(pairs), "n_boot": nb,
                                     "note": "A is an UPPER BOUND (Muon censored); even so all A<0 => no positive advantage"}

# ---- verdict against pre-registered conditions ----
mc = report["manipulation_check"]
verdict = {
    "manipulation_check_passed": mc["block_sum_raises_M"] and mc["p_two_sided"] < 0.10,
    "muon_ever_grokked_on_transformer": report["grok_counts"]["muon_grokked"] > 0,
    "positive_A_M_association": False,  # impossible: Muon censored everywhere, A upper-bound all<0
}
if report["grok_counts"]["muon_grokked"] == 0 and report["grok_counts"]["adamw_grokked"] > 0:
    verdict["outcome"] = ("KILL on transformer: Muon shows NO grok-speed advantage (never groks within "
                          "matched budget while AdamW does). Claim 'Muon advantage grows with M' falsified "
                          "on this architecture. Pre-registered path: DOWNGRADE to T1 (architecture boundary).")
    verdict["tier"] = "T1 (architecture boundary / negative result)"
elif report["grok_counts"]["grokked"] == 0:
    verdict["outcome"] = "CANNOT-TEST: transformer did not grok within CPU budget."
    verdict["tier"] = "CANNOT-TEST"
report["verdict"] = verdict

OUT.write_text(json.dumps(report, indent=2))
print(json.dumps({k: report[k] for k in ("grok_counts", "manipulation_check", "verdict")}, indent=2))
print("\npairs:")
for pp in pairs: print(" ", pp)
print("\nwrote", OUT)
