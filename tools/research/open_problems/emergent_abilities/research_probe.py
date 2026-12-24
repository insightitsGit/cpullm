#!/usr/bin/env python3
"""Targeted grounded-question probes over the curated emergence corpus, to see whether the
engine returns cited quotes (even if Frontier/synthesis produced nothing). One Appliance session."""
import json, os, sys
from pathlib import Path
ROOT = Path("/home/user/cpullm"); sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")
from cpu_llm.pipeline import Appliance

NS = "frontier_emergent_abilitiescurated"
STATE = ROOT / "output" / "open_problems" / "frontier_emergent_abilities_curated" / "state"

PROBES = [
    "Are emergent abilities of large language models a mirage?",
    "What causes emergent abilities to appear abruptly?",
    "How does pretraining loss relate to emergent abilities?",
    "Can emergent abilities be predicted in advance?",
]

def main():
    rows = []
    with Appliance(namespace=NS, state_dir=str(STATE)) as app:
        for q in PROBES:
            r = app.ask(q)
            d = r.as_dict() if hasattr(r, "as_dict") else (r if isinstance(r, dict) else getattr(r, "__dict__", {}))
            st = d.get("answer_status") or d.get("status")
            txt = d.get("answer") or (d.get("reply", {}) or {}).get("text") or ""
            ev = d.get("answer_evidence") or []
            rows.append((q, st, txt, ev))
    for q, st, txt, ev in rows:
        print(f"\nQ: {q}\n  status={st}  citations={len(ev)}")
        print("  ans:", (txt[:300] if isinstance(txt, str) else str(txt)[:300]))
        for e in (ev or [])[:2]:
            if isinstance(e, dict):
                print(f"    [{e.get('document_id','')}] {(e.get('quote') or '')[:150]}")

if __name__ == "__main__":
    main()
