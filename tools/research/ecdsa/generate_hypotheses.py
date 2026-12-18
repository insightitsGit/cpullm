"""Object A: generate ECDSA hypotheses on the UPGRADED engine with the ECDSA foundation engaged.

Runs app.hypothesize(topic) and a screened Frontier over the ecdsafacts KB, with
CPU_LLM_FOUNDATION_MODE=query so crypto terms are typed/disambiguated. Dumps a triage-ready
receipt. Everything returned is UNVERIFIED_HYPOTHESIS by design; we triage honestly afterwards.

usage: python tools/research/ecdsa/generate_hypotheses.py [STATE_DIR] [NAMESPACE] [OUT.json]
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path

os.environ.setdefault("CPU_LLM_FOUNDATION_MODE", "query")
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

STATE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "ecdsafacts" / "state"
NAMESPACE = sys.argv[2] if len(sys.argv) > 2 else "ecdsafacts"
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / "output" / "ecdsa" / "hypothesize" / "foundation-run.json"

TOPICS = ["private key recovery", "nonce leakage", "lattice attack", "fault attack"]


def claim_view(c):
    if not isinstance(c, dict):
        return {"text": str(c)[:200]}
    return dict(
        text=c.get("text") or c.get("claim") or c.get("statement"),
        lead_status=c.get("lead_status") or c.get("status"),
        novelty=c.get("novelty"),
        score=c.get("score") or c.get("rank"),
        n_citations=len(c.get("citations") or c.get("support") or []),
        testable=bool(c.get("test") or c.get("experiment") or (c.get("lead_status") == "testable")),
    )


def main():
    from cpu_llm.pipeline import Appliance
    report = {"namespace": NAMESPACE, "foundation_mode": os.environ["CPU_LLM_FOUNDATION_MODE"],
              "hypothesize": {}, "frontier": {}}
    with Appliance(namespace=NAMESPACE, state_dir=str(STATE)) as app:
        for topic in TOPICS:
            try:
                res = app.hypothesize(topic)
                claims = res.get("claims") or res.get("ranked") or []
                report["hypothesize"][topic] = dict(
                    total=res.get("total_claims", len(claims)),
                    claim_status=res.get("claim_status"), promotion=res.get("promotion"),
                    claims=[claim_view(c) for c in claims],
                )
                print(f"[hypothesize] {topic}: {len(claims)} claims")
            except Exception as e:
                report["hypothesize"][topic] = {"error": repr(e)}
                print(f"[hypothesize] {topic}: ERROR {e!r}")
        # Screened Frontier (novelty-reviewed shortlist) on the main topic.
        try:
            fr = app.ask("Frontier: ECDSA private key recovery.", session_id="ecdsa-fnd",
                         frontier={"screen": True})
            front = fr.get("frontier") or {}
            hyps = front.get("hypotheses") or fr.get("hypotheses") or []
            report["frontier"] = dict(answer_status=fr.get("answer_status"),
                                      n=len(hyps), hypotheses=[claim_view(h) for h in hyps])
            print(f"[frontier screen] {len(hyps)} shortlisted")
        except Exception as e:
            report["frontier"] = {"error": repr(e)}
            print(f"[frontier screen] ERROR {e!r}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, default=str))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
