"""Look at ALL node responses (unscreened, up to ~50) for a topic that gave no hypothesis.

The gated Frontier run uses screen=True, which drops generic/near-duplicate entries and
keeps a shortlist. That is deliberately conservative. For topics that came back empty we
want to see everything the node produced before the screen, plus the rejected candidates
and their reasons, in case a better lead was hidden.

usage: python probe_unscreened.py "<anchor>" "<namespace>" "<state_dir>"
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")


def dump(tag, reply, out_path):
    data = reply.as_dict() if hasattr(reply, "as_dict") else reply
    fr = data.get("frontier") or {}
    hyps = fr.get("hypotheses") or []
    print(f"\n===== {tag} =====")
    print(f"status={fr.get('status')} scoped_edges={fr.get('scoped_edges')} "
          f"relation_edges={fr.get('relation_edges')} candidates={fr.get('candidates_generated')} "
          f"passed={fr.get('candidates_passed')} rejected={fr.get('candidates_rejected')}")
    print(f"{len(hyps)} hypotheses:")
    for i, h in enumerate(hyps):
        ch = h.get("check") or {}
        print(f"  [{i}] ({ch.get('lead_status')}) {h.get('text')}")
    surv = fr.get("survivors") or []
    if surv:
        print(f"survivors ({len(surv)}):")
        for s in surv[:50]:
            print("   -", (s.get("text") if isinstance(s, dict) else s))
    cf = fr.get("conceptual_frontier")
    if cf:
        print("conceptual_frontier:", json.dumps(cf, default=str)[:800])
    out_path.write_text(json.dumps(data, default=str, indent=1))
    print("wrote", out_path)


def main():
    anchor, ns, state = sys.argv[1], sys.argv[2], sys.argv[3]
    out = Path(state).parent / "unscreened_raw.json"
    from cpu_llm.pipeline import Appliance
    with Appliance(namespace=ns, state_dir=state) as app:
        reply = app.ask(f"Frontier: {anchor}.",
                        frontier={"screen": False, "deepen_top": 0,
                                  "limits": {"max_seconds": 120, "max_results": 50, "min_results": 1}})
        dump(f"UNSCREENED anchor={anchor!r} ns={ns}", reply, out)


if __name__ == "__main__":
    main()
