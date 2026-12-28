#!/usr/bin/env python3
"""Read PG.json, report the discriminator verdict + the manipulation check.

Manipulation check (CRUCIAL): did the depletion actually collapse effective rank?
If depleted eRank ~= fresh eRank at matched early steps, the rank lever had nothing
to act on, and the rank arm is NOT a fair test -- say so explicitly.
"""
import json, sys
from pathlib import Path
from statistics import mean

P = Path(sys.argv[1] if len(sys.argv) > 1 else
         "/home/user/cpullm/output/open_problems/plasticity_grokking/PG.json")
d = json.loads(P.read_text())
res = d["results"]
conds = []
for r in res:
    if r["cond"] not in conds:
        conds.append(r["cond"])


def by(c):
    return [r for r in res if r["cond"] == c]


def msafe(xs):
    xs = [x for x in xs if x is not None]
    return round(mean(xs), 1) if xs else None


def early_erank(r, upto=600):
    """mean effective rank over the first `upto` steps of the target task."""
    vals = [p["erank"] for p in r["trajectory"] if p["step"] <= upto and "erank" in p]
    return mean(vals) if vals else None


def min_erank(r):
    vals = [p["erank"] for p in r["trajectory"] if "erank" in p]
    return min(vals) if vals else None


print(f"config: p={d['cfg']['p']} wd={d['cfg']['wd']} rounds={d['cfg']['rounds']} "
      f"deplete_steps={d['cfg']['deplete_steps']}\n")
print(f"{'condition':18s} {'grok(mean)':>11s} {'start_dormant':>13s} {'eRank@≤600':>11s} {'min eRank':>10s}")
for c in conds:
    rs = by(c)
    gs = msafe([r["grok_step"] for r in rs])
    sd = msafe([r["depleted_dormant_at_start"] for r in rs])
    er = msafe([early_erank(r) for r in rs])
    mn = msafe([min_erank(r) for r in rs])
    print(f"{c:18s} {str(gs):>11s} {str(sd):>13s} {str(er):>11s} {str(mn):>10s}")

fresh = msafe([r["grok_step"] for r in by("fresh")])
dep = msafe([r["grok_step"] for r in by("depleted")])
elr = msafe([r["grok_step"] for r in by("depleted_elr")]) if by("depleted_elr") else None
rnk = msafe([r["grok_step"] for r in by("depleted_rank")]) if by("depleted_rank") else None

fresh_er = msafe([early_erank(r) for r in by("fresh")])
dep_er = msafe([early_erank(r) for r in by("depleted")])

print("\n=== manipulation check ===")
if fresh_er and dep_er:
    drop = 100 * (fresh_er - dep_er) / fresh_er
    print(f"effective rank at start: fresh={fresh_er}  depleted={dep_er}  (drop {drop:.1f}%)")
    if drop < 10:
        print("  -> depletion did NOT meaningfully collapse rank. The rank arm is a WEAK test.")
    else:
        print("  -> depletion DID collapse rank. The rank arm is a fair test.")

print("\n=== discriminator ===")
if fresh and dep:
    print(f"grokking delayed by depletion: {fresh} -> {dep} "
          f"({'YES' if dep > fresh * 1.1 else 'no/weak'})")
if elr is not None:
    print(f"ELR re-warm restores grokking: {dep} -> {elr} "
          f"({'YES' if elr <= fresh * 1.1 else 'partial' if elr < dep else 'no'})")
if rnk is not None:
    print(f"rank-reset restores grokking:  {dep} -> {rnk} "
          f"({'YES' if rnk <= fresh * 1.1 else 'partial' if rnk < dep else 'no'})")
