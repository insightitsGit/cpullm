"""Replay the fresh examples through CPU-LLM document QA."""
import json
from pathlib import Path
import sys
from uuid import uuid4

from cpu_llm.access import CallerContext
from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance


ROOT = Path(__file__).resolve().parent


def main():
    fixture = json.loads((ROOT / "fresh-verifier-checks.json").read_text(encoding="utf-8"))
    existing = sys.argv[1] if len(sys.argv) > 1 else None
    recovery = {"staged": True, "trace": True} if "--staged" in sys.argv[3:] else None
    namespace = existing or ("fresh-verifier-" + uuid4().hex[:8])
    cases = []
    for i, case in enumerate(fixture["birth_comparisons"], 1):
        passages = tuple(case["prompt"].splitlines()[:-1])
        cases.append((f"birth-{i:02}", case["question"], passages, case["expected"]))
    for i, case in enumerate(fixture["clarifications"], 1):
        question = case["question"]
        evidence = (f"Question asked: {question}\nUser's reply: {case['reply']}",)
        cases.append((f"clarification-{i:02}", question, evidence, case["expected"]))
    results = []
    with Appliance(namespace=namespace, state_dir=ROOT / namespace) as app:
        if existing is None:
            app.ingest([SourceDocument(source, paragraphs) for source, _, paragraphs, _ in cases])
        for source, question, _, expected in cases:
            caller = CallerContext.make(app.tenant_id, "fresh-evaluation", {source + "-p"})
            reply = app.ask(question, caller=caller, recovery=recovery)
            status = reply.get("answer_status") or reply.get("status") or "missing_status"
            body = (reply.get("reply") or {}).get("text")
            inventory = app.chunk_inventory(source, caller=caller)
            results.append({"id": source, "question": question, "expected": expected,
                            "status": status, "reply": body, "indexed_chunks": inventory.get("chunk_count"),
                            "citations": reply.get("answer_evidence", []),
                            "answer_diagnostics": reply.get("answer_diagnostics"),
                            "judgment": reply.get("judgment"),
                            "staged_recovery": reply.get("staged_recovery")})
            print(source, status, flush=True)
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "fresh-verifier-cpu-replay.json"
    output.write_text(
        json.dumps({"namespace": namespace, "cases": results}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
