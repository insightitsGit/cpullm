#!/usr/bin/env python3
"""Run the engine's Research (cited literature synthesis) node over the curated
emergence corpus already ingested in the frontier_emergent_abilitiescurated namespace.

This is the engine's proper mode for ML prose: grounded, cited summarization rather than
typed-edge Frontier bridging. Writes RESEARCH.json (reply + evidence) for the record."""
import json, os, sys
from pathlib import Path

ROOT = Path("/home/user/cpullm")
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")

from cpu_llm.pipeline import Appliance

NS = "frontier_emergent_abilitiescurated"
STATE = ROOT / "output" / "open_problems" / "frontier_emergent_abilities_curated" / "state"
OUT = ROOT / "output" / "open_problems" / "emergent_abilities"

QUESTION = (
    "Write a detailed report about emergent abilities of large language models, covering whether "
    "abrupt capability jumps are a real phenomenon or an artifact of discontinuous evaluation "
    "metrics, and how scale, pretraining loss, and metric choice relate to measured emergence."
)


def main():
    with Appliance(namespace=NS, state_dir=str(STATE)) as app:
        reply = app.ask(QUESTION)
    d = reply.as_dict() if hasattr(reply, "as_dict") else (reply if isinstance(reply, dict) else getattr(reply, "__dict__", {}))
    status = d.get("answer_status") or d.get("status")
    text = d.get("answer") or (d.get("reply", {}) or {}).get("text") or d.get("message") or ""
    ev = d.get("answer_evidence") or []
    json.dump({"question": QUESTION, "answer_status": status, "answer": text, "evidence": ev},
              open(OUT / "RESEARCH.json", "w"), default=str, indent=1)
    print("answer_status:", status)
    print("\n=== SYNTHESIS ===\n")
    print(text if isinstance(text, str) else json.dumps(text, default=str, indent=1))
    print("\n=== EVIDENCE (", len(ev), "citations) ===")
    for e in (ev if isinstance(ev, list) else [])[:12]:
        doc = (e.get("document_id") or e.get("source") or "") if isinstance(e, dict) else str(e)
        q = (e.get("quote") or "")[:160] if isinstance(e, dict) else ""
        print(f"  [{doc}] {q}")
    print("\nwrote", OUT / "RESEARCH.json")


if __name__ == "__main__":
    main()
