"""Driver: show the 18-node panel DISCRIMINATE true vs false ECDSA claims once grounded with opposing evidence.

UNGROUNDED = app.reason_about(subject, relation, object, premises=[one affirming premise])  -> near-constant conflict.
GROUNDED   = grounded_panel(...) with the real forward chain + opposing KB edges supplied to the panel.

Advisory only. index_write stays off; every verdict is an UNVERIFIED_HYPOTHESIS. Does not break the ECDLP.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research"))

import propose_methods as PM  # noqa: E402
from grounded_panel import grounded_panel  # noqa: E402


# (subject, relation, object, expected) -- true attack chains vs false defense claims.
CLAIMS = [
    ("nonce reuse", "enables", "private key recovery", "supported"),
    ("the hidden number problem", "enables", "private key recovery", "supported"),
    ("Side channel attacks", "enables", "private key recovery", "supported"),
    ("deterministic nonces", "enables", "private key recovery", "against"),
    ("a fresh random nonce", "enables", "private key recovery", "against"),
]


def ungrounded(app, subject, relation, object):
    prem = [dict(document_id="affirm", quote=f"{subject} {relation} {object}.",
                 subject=subject, relation=relation, object=object, start=0,
                 end=len(f"{subject} {relation} {object}."))]
    ev = app.reason_about(subject, relation, object, premises=prem)
    return dict(consensus=ev.get("consensus"), conflict=ev.get("conflict"),
                applied=ev.get("applied"), rationale=ev.get("rationale"))


def main():
    state_dir = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "output" / "ecdsamath" / "state")
    namespace = sys.argv[2] if len(sys.argv) > 2 else "ecdsamath"
    out_dir = ROOT / "output" / "ecdsa" / "graph"
    out_dir.mkdir(parents=True, exist_ok=True)

    from cpu_llm.pipeline import Appliance

    with Appliance(namespace=namespace, state_dir=state_dir) as app:
        rows, _ = app.index.strict_source_rows(None)
        adj, label = PM.build_edges(rows)
        counter_adj = PM.build_counter_edges(rows)
        encode = getattr(getattr(app, "index", None), "encode", None)

        results = []
        for subject, relation, object, expected in CLAIMS:
            ung = ungrounded(app, subject, relation, object)
            gnd = grounded_panel(subject, relation, object, adj, counter_adj, label, rows, encode=encode)
            ok = gnd["verdict"] == expected
            results.append(dict(subject=subject, relation=relation, object=object,
                                expected=expected, ungrounded=ung, grounded=gnd, discriminated=ok))

    print("=" * 96)
    print("GROUNDING THE 18-NODE PANEL WITH OPPOSING EVIDENCE  (advisory, UNVERIFIED_HYPOTHESIS)")
    print("=" * 96)
    for r in results:
        g = r["grounded"]
        u = r["ungrounded"]
        print(f"\nCLAIM: {r['subject']} --{r['relation']}--> {r['object']}   [expected: {r['expected']}]")
        print(f"  UNGROUNDED panel : consensus={u['consensus']}  conflict={u['conflict']}  "
              f"-> no discrimination (same shape for every claim)")
        print(f"  GROUNDED  panel  : verdict={g['verdict'].upper()}  ({g['why']})")
        print(f"      path            = {g['path']}")
        print(f"      opposing edges  = {len(g['opposing'])}"
              + ("" if not g["opposing"] else "  e.g. " + g["opposing"][0]["edge"]))
        print(f"      argumentation   = {g['argumentation']}   nonmonotonic={g['nonmonotonic']}   "
              f"support_mean={g['support_mean']}")
        print(f"      match expected  = {'YES' if r['discriminated'] else 'NO'}")

    hits = sum(1 for r in results if r["discriminated"])
    print("\n" + "=" * 96)
    print(f"DISCRIMINATION: {hits}/{len(results)} claims matched expected verdict.")
    print("Grounding supplies the panel the true forward chain AND opposing KB edges, so argumentation")
    print("flips 1.0 (true attack, no opposition) vs 0.0 (false claim: defense edges / no path).")
    print("=" * 96)

    receipt = out_dir / "grounded-panel.json"
    receipt.write_text(json.dumps(dict(
        schema="grounded-panel-driver-v1", claim_status="UNVERIFIED_HYPOTHESIS",
        index_write=False, namespace=namespace, discrimination=f"{hits}/{len(results)}",
        results=results), indent=2))
    print(f"\nReceipt: {receipt}")


if __name__ == "__main__":
    main()
