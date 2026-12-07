"""Discovery over the ECDLP KB, focused on the quantum resolution of the elliptic curve discrete logarithm.

Per topic: Discovery Synthesis (Frontier + invention seeds -> recombination / alternative mechanisms / competing
explanations, contradiction-gated, novelty- and diversity-ranked) with the advisory eighteen-node reasoning panel
attached to the top survivors, plus the reasoning-node conceptual recovery pass. Every hypothesis is
UNVERIFIED by design: the panel and recovery are advisory, write nothing, and never change the deterministic
score. One snapshot of the authorized rows is shared across topics.

usage: python tools/research/ecdlp/run_discovery.py STATE_DIR OUTDIR [NAMESPACE]
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from cpu_llm.compound.discovery.synthesis import run_synthesis  # noqa: E402
from cpu_llm.pipeline import Appliance  # noqa: E402

TOPICS = [
    "quantum attack on the elliptic curve discrete logarithm problem",
    "Shor algorithm resource estimates for breaking secp256k1",
    "fault-tolerant quantum computation of the elliptic curve discrete logarithm",
    "windowed arithmetic and Toffoli count for elliptic-curve point addition on a quantum computer",
    "the elliptic curve discrete logarithm problem",
]
REASONING_TOP = 5
MAX_SECONDS = 120.0


def slug(text):
    return "".join(c if c.isalnum() else "-" for c in text.casefold()).strip("-")[:60]


def hyp_brief(h):
    r = h.get("reasoning") or {}
    return dict(text=h.get("text"), score=h.get("score"), novelty=h.get("novelty"),
                lead_status=(h.get("check") or {}).get("lead_status"),
                citations=len(h.get("citations") or h.get("premises") or []),
                panel=None if not r else dict(consensus=r.get("consensus"), conflict=r.get("conflict"),
                                              applied=r.get("applied"), by_family=r.get("by_family"),
                                              rationale=r.get("rationale")))


def recovery_brief(rec):
    leads = rec.get("leads") or []
    return dict(status=rec.get("status"), nodes=rec.get("nodes_used"), leads_returned=len(leads),
                top=[dict(text=l.get("text"), belief=(l.get("ensemble") or {}).get("evidential_belief"),
                          sources=(l.get("ensemble") or {}).get("sources")) for l in leads[:5]])


def main():
    state, out = Path(sys.argv[1]), Path(sys.argv[2])
    namespace = sys.argv[3] if len(sys.argv) > 3 else "ecdlp"
    (out / "receipts").mkdir(parents=True, exist_ok=True)
    log = dict(namespace=namespace, reasoning_top=REASONING_TOP, topics=[])
    with Appliance(namespace=namespace, state_dir=state) as app:
        rows, _ = app.index.strict_source_rows(None)
        print(f"snapshot rows={len(rows)} namespace={namespace}", flush=True)
        for topic in TOPICS:
            t0 = time.perf_counter()
            syn = run_synthesis(topic, rows, options={"reasoning_top": REASONING_TOP, "max_seconds": MAX_SECONDS},
                                app=app, run_id=f"syn-{slug(topic)}")
            rec = app.reasoning_recovery(topic, rows=rows)
            hyps = syn.get("hypotheses") or []
            entry = dict(topic=topic, seconds=round(time.perf_counter() - t0, 1),
                         synthesis=dict(status=syn.get("status"), returned=len(hyps),
                                        reasoned=syn.get("reasoned"), incomplete=syn.get("incomplete"),
                                        stop_reason=(syn.get("report") or {}).get("stop_reason")
                                        if isinstance(syn.get("report"), dict) else None,
                                        hypotheses=[hyp_brief(h) for h in hyps[:REASONING_TOP]]),
                         recovery=recovery_brief(rec))
            (out / "receipts" / f"synthesis-{slug(topic)}.json").write_text(
                json.dumps({k: v for k, v in syn.items() if k != "reply"}, indent=1, default=str), "utf-8")
            (out / "receipts" / f"recovery-{slug(topic)}.json").write_text(
                json.dumps(rec, indent=1, default=str), "utf-8")
            log["topics"].append(entry)
            top = entry["synthesis"]["hypotheses"][0] if entry["synthesis"]["hypotheses"] else None
            print(f"SYN {syn.get('status'):>14}  {len(hyps):2d} hyps (reasoned {syn.get('reasoned')})  "
                  f"REC {rec.get('status')} {recovery_brief(rec)['leads_returned']} leads  {topic}", flush=True)
            if top:
                p = top.get("panel") or {}
                print(f"    top: {str(top['text'])[:90]}  score={top['score']}  "
                      f"panel(consensus={p.get('consensus')}, conflict={p.get('conflict')})", flush=True)
    (out / "discovery-run.json").write_text(json.dumps(log, indent=1, ensure_ascii=False, default=str), "utf-8")
    print("\nWROTE", out / "discovery-run.json", flush=True)


if __name__ == "__main__":
    main()
