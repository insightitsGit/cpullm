"""Pipeline stage after Frontier+Deepen: route every lead by engine lead_status.

Reads each topic's frontier_raw.json (already Deepened inside the Frontier call), extracts per
lead: text, check.lead_status, check.verdict, scores{source_support,deductive_relevance,novelty},
falsification_test, assumptions, citations (doc ids). Routes per the SOP rule:
  testable                 -> ready experiment -> carry to Gate 1 (prior-art)
  needs_semantic_resolution/contested_tension -> resolve_first (NOT an experiment)
  coverage_gap             -> add sources
  incomplete               -> budget stop
Writes routing.json + a human table. No engine recompute (pure read) -> no CPU contention.
"""
from __future__ import annotations
import json, glob, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
KB = ROOT / "output" / "open_problems" / "gpt10" / "kb"


def cite_ids(cits):
    out = []
    for c in cits or []:
        if isinstance(c, dict):
            out.append(c.get("document_id") or c.get("id") or "")
        else:
            out.append(str(c))
    return [x for x in out if x][:6]


def main():
    rows = []
    by_status = {}
    for f in sorted(glob.glob(str(KB / "t*" / "frontier_raw.json"))):
        tid = os.path.basename(os.path.dirname(f))
        d = json.load(open(f))
        fr = d.get("frontier", {}) or {}
        topic = fr.get("topic", tid)
        for h in (fr.get("hypotheses") or []):
            chk = h.get("check") or {}
            sc = h.get("scores") or {}
            ls = chk.get("lead_status") or h.get("lead_status") or "unknown"
            by_status[ls] = by_status.get(ls, 0) + 1
            rows.append({
                "tid": tid, "topic": topic,
                "text": h.get("text", ""),
                "lead_status": ls,
                "verdict": chk.get("verdict"),
                "novelty": sc.get("novelty"),
                "source_support": sc.get("source_support"),
                "deductive_relevance": sc.get("deductive_relevance"),
                "falsification_test": h.get("falsification_test"),
                "assumptions": h.get("assumptions"),
                "citations": cite_ids(h.get("citations")),
            })
    # rank: testable first, then by novelty*source_support
    order = {"testable": 0, "contested_tension": 1, "needs_semantic_resolution": 2,
             "coverage_gap": 3, "incomplete": 4, "unknown": 5}
    rows.sort(key=lambda r: (order.get(r["lead_status"], 9),
                             -((r["novelty"] or 0) * (r["source_support"] or 0))))
    out = {"n_leads": len(rows), "by_lead_status": by_status, "leads": rows}
    (KB / "routing.json").write_text(json.dumps(out, indent=1))

    print(f"=== {len(rows)} leads across 10 topics ===")
    print("lead_status histogram:", json.dumps(by_status, indent=0))
    testable = [r for r in rows if r["lead_status"] == "testable"]
    print(f"\nTESTABLE (-> Gate 1 prior-art): {len(testable)}")
    for r in testable:
        print(f"  [{r['tid']}] nov={r['novelty']} ss={r['source_support']} {r['text'][:110]}")
    print("\nTOP non-testable by score (resolve-first / add-sources):")
    for r in [x for x in rows if x["lead_status"] != "testable"][:12]:
        print(f"  [{r['tid']}] {r['lead_status']} nov={r['novelty']} {r['text'][:95]}")
    print("\nwrote", KB / "routing.json")


if __name__ == "__main__":
    main()
