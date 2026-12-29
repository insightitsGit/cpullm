"""Run the REAL CPU-LLM engine (Stages 1,3,4,5) over each of the 10 GPT AI topics.

For each topic: fetch a real arXiv abstract corpus -> ingest each as a cited SourceDocument ->
validate_kb coverage gate -> ask("Frontier: <topic>.", frontier={screen, deepen_top}) which
extracts typed relations from the abstracts, enumerates relation combinations, filters them
abductive->deductive->pre-thinker, screens for novelty, and Deepens the top entries (evidence
for/against + test plan + lead_status). Every entry is UNVERIFIED_HYPOTHESIS.

This is the consumption the earlier web-only triage skipped. No user identity is ever sent; only
the arXiv query goes out (UA via urllib default in reused fetch_arxiv). Reuses the audited
frontier_discovery.fetch_arxiv.

usage: python -I tools/research/open_problems/gpt10/run_kb10.py [N_ABSTRACTS] [only_tid]
env:   VECTORPRISM_PG_DSN, CPU_LLM_STATE_DIR, HF_HUB_OFFLINE=1
"""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
from frontier_discovery import fetch_arxiv  # audited arXiv Atom fetch

PROG = Path(os.environ.get("KB10_PROG", "/tmp/kb10_prog.txt"))
OUT = ROOT / "output" / "open_problems" / "gpt10" / "kb"
OUT.mkdir(parents=True, exist_ok=True)

# (tid, topic anchor used for validate_kb + Frontier, arXiv query)
TOPICS = [
    (1, "long-horizon agent reliability",
        'abs:"long-horizon" AND (abs:agent OR abs:agentic) AND (abs:failure OR abs:error OR abs:reliability)'),
    (2, "agent prompt injection provenance",
        '(abs:"prompt injection" OR abs:provenance) AND (abs:agent OR abs:"tool use") AND abs:trust'),
    (3, "agent evaluation reliability",
        '(abs:agent OR abs:agentic) AND abs:evaluation AND (abs:benchmark OR abs:"real-world" OR abs:reliability)'),
    (4, "agent memory retrieval",
        '(abs:agent OR abs:LLM) AND abs:memory AND (abs:retrieval OR abs:temporal OR abs:forgetting)'),
    (5, "world model prediction",
        'abs:"world model" AND (abs:prediction OR abs:"action-conditioned" OR abs:planning OR abs:causal)'),
    (6, "adaptive inference compute",
        '(abs:"test-time" OR abs:"inference-time") AND (abs:compute OR abs:reasoning) AND (abs:adaptive OR abs:budget)'),
    (7, "mechanistic interpretability causal validation",
        'abs:"mechanistic interpretability" AND (abs:circuit OR abs:feature) AND (abs:causal OR abs:faithfulness OR abs:intervention)'),
    (8, "model collapse synthetic data",
        'abs:"model collapse" AND abs:synthetic AND (abs:recursive OR abs:tail OR abs:diversity)'),
    (9, "clinical AI agent safety",
        '(abs:clinical OR abs:medical) AND abs:agent AND (abs:safety OR abs:workflow OR abs:uncertainty)'),
    (10, "inference energy efficiency",
        'abs:(energy) AND abs:inference AND (abs:efficiency OR abs:"test-time scaling" OR abs:token)'),
]


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with PROG.open("a") as f:
        f.write(line + "\n")


def run_topic(tid, topic, query, n):
    from cpu_llm.pipeline import Appliance
    from cpu_llm.documents import SourceDocument
    t0 = time.time()
    log(f"T{tid} '{topic}': fetching corpus...")
    arts = fetch_arxiv(query, n)
    tdir = OUT / f"t{tid:02d}"
    tdir.mkdir(parents=True, exist_ok=True)
    (tdir / "corpus.json").write_text(json.dumps(arts, indent=1))
    rec = {"tid": tid, "topic": topic, "query": query, "n_docs": len(arts)}
    if not arts:
        rec["error"] = "no abstracts"
        log(f"T{tid}: NO ABSTRACTS")
        (tdir / "result.json").write_text(json.dumps(rec, indent=1))
        return rec
    ns = f"gpt10_t{tid}"
    state = tdir / "state"
    with Appliance(namespace=ns, state_dir=str(state)) as app:
        for aid, title, parts in arts:
            doc = SourceDocument(f"arxiv{aid}", tuple([title, *parts]) if title else tuple(parts))
            app.ingest(doc)
        log(f"T{tid}: ingested {len(arts)} docs; validate_kb...")
        try:
            vrep = app.validate_kb(topic)
            er = vrep.get("engine_readiness", {})
            rec["grade"] = vrep.get("grade")
            rec["topic_document_share"] = er.get("topic_document_share")
            rec["relations"] = er.get("relations")
            rec["weak_relation_share"] = er.get("weak_relation_share")
        except Exception as ex:
            rec["validate_error"] = str(ex)
        log(f"T{tid}: grade={rec.get('grade')} cov={rec.get('topic_document_share')} rel={rec.get('relations')}; Frontier...")
        reply = app.ask(f"Frontier: {topic}.",
                        frontier={"screen": True, "deepen_top": 5,
                                  "limits": {"max_seconds": 120, "max_results": 40, "min_results": 8}})
    data = reply.as_dict() if hasattr(reply, "as_dict") else (reply if isinstance(reply, dict) else getattr(reply, "__dict__", {}))
    (tdir / "frontier_raw.json").write_text(json.dumps(data, default=str, indent=1))
    fr = data.get("frontier") or {}
    hyps = (fr.get("hypotheses") if isinstance(fr, dict) else None) or []
    rec["status"] = fr.get("status")
    rec["candidates_generated"] = fr.get("candidates_generated")
    rec["candidates_passed"] = fr.get("candidates_passed")
    rec["n_hypotheses"] = len(hyps)
    leads = []
    for h in hyps:
        leads.append({
            "text": h.get("text") or h.get("statement") or f"{h.get('subject')} -> {h.get('object')}",
            "lead_status": h.get("lead_status") or h.get("status"),
            "citations": [str(c) for c in (h.get("citations") or h.get("documents") or [])][:5],
            "novelty": h.get("novelty") or h.get("novelty_review"),
        })
    rec["leads"] = leads
    rec["seconds"] = round(time.time() - t0, 1)
    (tdir / "result.json").write_text(json.dumps(rec, indent=1))
    log(f"T{tid}: DONE n_hyps={len(hyps)} status={rec.get('status')} ({rec['seconds']}s)")
    return rec


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 40
    only = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else None
    PROG.write_text("")
    summary = []
    for tid, topic, query in TOPICS:
        if only and tid != only:
            continue
        try:
            summary.append(run_topic(tid, topic, query, n))
        except Exception as ex:
            log(f"T{tid}: EXCEPTION {ex!r}")
            summary.append({"tid": tid, "topic": topic, "error": repr(ex)})
        (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    log(f"ALL DONE: {len(summary)} topics")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
