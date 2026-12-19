"""Robustness of ABC rediscovery under a NOISY, contaminated KB.

The clean controls sweep (biomed_controls.py) showed 6/6 rediscovery on tidy held-out KBs. The open
question: does that survive noise, or is it a clean-room artifact? For each positive case we keep the
true A-B / B-C mechanism facts (A-C removed) and then CONTAMINATE the KB with:

  * dangling distractors   -- mechanisms wired only to A, or only to C (shared with neither target),
  * decoy targets          -- other "diseases" D sharing 1 intermediate with A (below the >=2 threshold),
  * one SPURIOUS bridge     -- a decoy D* wired to A through 2 pure-noise intermediates, so a false
                              A->D* bridge DOES fire (>=2 shared).

Robustness is three claims, checked per case:
  (R1) the true A->C link still surfaces as a bridge (rediscovery survives noise),
  (R2) the true A->C link ranks at or above every spurious bridge (true cases have 3-4 real shared
       mechanisms; the planted decoy has exactly 2), and
  (R3) the independent oracle NEVER returns CONFIRMED for a spurious bridge -- noise yields candidates,
       never false confirmations.

Pure edge logic + the independent oracle; no engine, no DB. Deterministic.

usage: python tools/research/open_problems/biomed_noise.py
"""
from __future__ import annotations
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "research"))
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
from orchestrate_discovery import _abc_bridges          # pure edge logic (no cpu_llm at import)
from independent_verify import verify_biomed_abc         # imports NO cpu_llm (asserted in that file)

BASE = ROOT / "output" / "open_problems" / "biomed_noise"

# true positives: (case, A, C, real shared intermediates)
CASES = [
    ("magnesium_migraine", "magnesium", "migraine", ["vasospasm", "platelet aggregation", "serotonin", "calcium channel"]),
    ("fishoil_raynaud", "fish oil", "raynaud", ["blood viscosity", "platelet aggregation", "vasodilation"]),
    ("sildenafil_pah", "sildenafil", "pulmonary hypertension", ["pde5", "cgmp", "vasodilation"]),
    ("thalidomide_myeloma", "thalidomide", "multiple myeloma", ["angiogenesis", "tnf alpha", "immune modulation"]),
    ("aspirin_crc", "aspirin", "colorectal cancer", ["cox2", "inflammation", "prostaglandins"]),
    ("minoxidil_hairloss", "minoxidil", "hair loss", ["vasodilation", "potassium channel", "blood flow"]),
]

# contamination tokens (generic, unrelated to any true mechanism above)
A_ONLY = ["hepatic clearance", "renal excretion", "plasma protein binding"]   # wired only to A
C_ONLY = ["genetic predisposition", "age factor", "seasonal variation"]       # wired only to C
DECOY_TARGETS = ["seasonal allergy", "tension headache"]                      # share 1 with A -> no bridge
SPURIOUS_TARGET = "decoy syndrome x"                                          # share 2 NOISE mids -> false bridge
SPURIOUS_MIDS = ["noise pathway alpha", "noise pathway beta"]


def build(case, a, c, mids):
    d = BASE / case
    d.mkdir(parents=True, exist_ok=True)
    edges, seeds, paras = [], [], []

    def link(x, y, tag):
        edges.append(dict(subject=x, object=y))
        seeds.append(dict(subject=x, relation="affects", object=y, conditions=[tag]))
        paras.append(f"{x.capitalize()} affects {y}.")

    # true signal (A-C intentionally absent)
    for b in mids:
        link(a, b, "A-B"); link(b, c, "B-C")
    # noise: dangling distractors
    for b in A_ONLY:
        link(a, b, "noise-A")
    for b in C_ONLY:
        link(b, c, "noise-C")
    # noise: decoy targets that share exactly ONE real intermediate with A (below threshold -> no bridge)
    for dt in DECOY_TARGETS:
        link(mids[0], dt, "decoy")
    # noise: one SPURIOUS bridge -- A reaches decoy_syndrome_x via 2 pure-noise mechanisms
    for b in SPURIOUS_MIDS:
        link(a, b, "noise-spur"); link(b, SPURIOUS_TARGET, "noise-spur")

    (d / "sources.json").write_text(json.dumps([{"name": f"{case} noisy KB", "paragraphs": paras}], indent=1))
    (d / "seeds.json").write_text(json.dumps(seeds, indent=1))
    return d, edges


def run_case(case, a, c, mids):
    d, edges = build(case, a, c, mids)
    bridges = _abc_bridges(edges)
    bridges.sort(key=lambda b: b["score"], reverse=True)   # same ordering the driver feeds the re-ranker
    # (R1/R2) locate the true A->C bridge and its rank among all bridges
    true_rank, true_lead = None, None
    for i, b in enumerate(bridges, 1):
        if {b["subject"], b["object"]} == {a, c}:
            true_rank, true_lead = i, b
            break
    # spurious bridges = every bridge that is not the true A->C link
    spurious = [b for b in bridges if {b["subject"], b["object"]} != {a, c}]
    # (R3) the oracle must not CONFIRM any spurious bridge
    spur_results = []
    for b in spurious:
        v = verify_biomed_abc(b, str(d))
        spur_results.append(dict(pair=f'{b["subject"]}->{b["object"]}', n_shared=len(b["shared_intermediates"]),
                                 oracle=v["result"], external=v["external_validation"][:40]))
    spur_confirmed = [s for s in spur_results if "CONFIRMED" in s["external"]]
    tv = verify_biomed_abc(true_lead, str(d)) if true_lead else {}
    return dict(case=case, a=a, c=c, n_bridges=len(bridges),
                true_surfaced=true_rank is not None, true_rank=true_rank,
                true_n_shared=len(true_lead["shared_intermediates"]) if true_lead else 0,
                true_oracle=tv.get("result"), true_external=(tv.get("external_validation") or "")[:40],
                n_spurious=len(spurious), spurious_confirmed=len(spur_confirmed),
                spurious=spur_results)


def main():
    BASE.mkdir(parents=True, exist_ok=True)
    rows = [run_case(*c) for c in CASES]
    surfaced = sum(1 for r in rows if r["true_surfaced"])
    ranked_top = sum(1 for r in rows if r["true_surfaced"] and r["true_rank"] <= r["n_spurious"] + 1
                     and r["true_n_shared"] >= max([s["n_shared"] for s in r["spurious"]] + [0]))
    false_confirms = sum(r["spurious_confirmed"] for r in rows)
    summary = dict(cases=len(rows),
                   true_surfaced_under_noise=surfaced,                  # R1
                   true_outranks_spurious=ranked_top,                   # R2
                   spurious_bridges_total=sum(r["n_spurious"] for r in rows),
                   spurious_falsely_confirmed=false_confirms,           # R3 (must be 0)
                   rows=rows)
    (BASE / "ROBUSTNESS.json").write_text(json.dumps(summary, indent=2))
    print(f"R1 true link surfaces under noise : {surfaced}/{len(rows)}")
    print(f"R2 true link outranks every spurious: {ranked_top}/{len(rows)}")
    print(f"R3 spurious bridges falsely CONFIRMED: {false_confirms} (of {summary['spurious_bridges_total']} spurious; must be 0)")
    for r in rows:
        print(f"  {r['case']:22s} true rank={r['true_rank']}/{r['n_bridges']} shared={r['true_n_shared']} "
              f"ext={r['true_external']!r} | spurious={r['n_spurious']} confirmed={r['spurious_confirmed']}")
    print("wrote", BASE / "ROBUSTNESS.json")


if __name__ == "__main__":
    main()
