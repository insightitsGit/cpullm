"""Probe the ECDLP namespace with the crypto semantic foundation ENGAGED (query mode).

Shows the typed layer now (a) resolves crypto terms to concepts, (b) carries the real attack
taxonomy with conditions, and (c) surfaces the genuine classical foothold as typed, grounded
structure -- not as a break. Honest: every foundation entry is research-seed / draft_rule.

usage: python tools/research/ecdlp/foundation_probe.py [STATE_DIR] [OUT.json]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("CPU_LLM_FOUNDATION_MODE", "query")

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

STATE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "ecdlp" / "state"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output" / "ecdlp" / "foundation-probe.json"
NAMESPACE = sys.argv[3] if len(sys.argv) > 3 else "ecdlp"

# Typed questions aimed at the genuine frontier. Each is (subject, relation, object).
QUESTIONS = [
    ("index calculus", "requires", "point decomposition"),
    ("point decomposition", "requires", "Grobner basis"),
    ("summation polynomial", "requires", "Grobner basis"),
    ("index calculus", "applies_to_field", "extension field"),
    ("Pollard rho", "solves", "ECDLP"),
    ("anomalous curve", "solves", "ECDLP"),
    ("MOV attack", "requires", "embedding degree"),
    # control: a TRUE-but-uningested resistance claim stays ungrounded (honest abstention)
    ("ECDLP", "resists", "index calculus"),
]


def typed_view():
    """DB-free: what the foundation knows, so the report stands even if a query abstains."""
    from cpu_llm.foundation_store import bundled_foundation
    st = bundled_foundation()
    foothold = {
        "release": st.release,
        "ecdlp_neighborhood": list(st.neighbors("ecdlp")),
        "index_calculus_chain": list(st.neighbors("index_calculus")),
        "field_dependence_rule": [r for r in st.rule_candidates(
            ["index_calculus", "prime_field", "extension_field"])],
        "point_decomposition_rule": [r for r in st.rule_candidates(
            ["point_decomposition", "groebner_basis"])],
    }
    return foothold


def main():
    from cpu_llm.pipeline import Appliance
    report = {"state_dir": str(STATE), "foundation_mode": os.environ["CPU_LLM_FOUNDATION_MODE"],
              "typed_foundation": typed_view(), "queries": []}
    report["namespace"] = NAMESPACE
    with Appliance(namespace=NAMESPACE, state_dir=str(STATE)) as app:
        for s, r, o in QUESTIONS:
            try:
                res = app.reason_about(s, r, o, context=True)
            except Exception as e:  # abstention / no rows is a legitimate honest outcome
                report["queries"].append(dict(subject=s, relation=r, object=o, error=repr(e)))
                continue
            verdict = res.get("verdict") or res.get("label")
            foundation_path = res.get("schema") == "sfg-reasoning-panel-v1"
            report["queries"].append(dict(
                subject=s, relation=r, object=o,
                verdict=verdict,
                foundation_path=foundation_path,          # did the typed branch run?
                claim_status=res.get("claim_status"),     # must stay UNVERIFIED_HYPOTHESIS
                promotion=res.get("promotion"),           # must stay blocked
                coverage=res.get("coverage"),             # 1.0 iff a cited source statement matched
                n_source_statements=len(res.get("source_statements", []) or []),
                citations=[dict(quote=ss.get("sentence") or ss.get("quote"),
                                document_id=ss.get("document_id"))
                           for ss in (res.get("source_statements") or [])],
                rule_candidates=[rc.get("id") if isinstance(rc, dict) else rc
                                 for rc in (res.get("rule_candidates") or [])],
                support=res.get("support"),
                n_nodes=len(res.get("nodes", []) or []),
            ))
            tag = "FOUNDATION" if foundation_path else "panel"
            print(f"[{tag}] cov={res.get('coverage')} src={len(res.get('source_statements',[]) or [])} "
                  f"rules={len(res.get('rule_candidates') or [])}  {s} --{r}--> {o}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, default=str))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
