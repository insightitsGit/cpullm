"""Run the advisory multi-node reasoning recovery on the insufficient Frontier topics.

Reads out-combined/runs.json, takes every Frontier topic that returned insufficient_evidence or a
shortage, and runs ``app.reasoning_recovery`` on each against the loaded tenant. This exercises the exact
appliance path the discovery bridge and invention producer use: the dense-core encoder plus the reasoning
node ensemble (fuzzy membership, inductive source support, Dempster-Shafer belief, abductive convergence).
The deterministic Frontier result is left untouched; nothing is promoted or written to the index.

usage: reasoning_run.py RUNS.json OUTDIR NAMESPACE [--theta=0.62]
"""
import json
import pathlib
import sys
import time

from cpu_llm.pipeline import Appliance


def slug(text):
    return "".join(ch if ch.isalnum() else "-" for ch in text.casefold()).strip("-")[:60]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    runs_path, out, namespace = pathlib.Path(args[0]), pathlib.Path(args[1]), args[2]
    theta = next((float(a.split("=", 1)[1]) for a in sys.argv if a.startswith("--theta=")), 0.62)
    (out / "receipts").mkdir(parents=True, exist_ok=True)
    runs = json.loads(runs_path.read_text())
    topics = [(r["problem"], r["topic"]) for r in runs["runs"]
              if r["kind"] == "frontier" and r["answer_status"] in ("insufficient_evidence", "shortage")]
    log = dict(namespace=namespace, theta=theta, source=str(runs_path), runs=[])
    with Appliance(namespace=namespace) as app:
        rows, _ = app.index.strict_source_rows(None)
        log["chunks"] = len(rows)
        for problem, topic in topics:
            t0 = time.perf_counter()
            receipt = app.reasoning_recovery(topic, rows=rows, theta=theta)
            seconds = round(time.perf_counter() - t0, 1)
            (out / "receipts" / f"reasoning-{problem}-{slug(topic)}.json").write_text(
                json.dumps(dict(problem=problem, topic=topic, seconds=seconds, receipt=receipt),
                           indent=1, ensure_ascii=False, default=str))
            leads = receipt.get("leads") or []
            top = leads[0]["ensemble"]["evidential_belief"] if leads else 0.0
            log["runs"].append(dict(problem=problem, topic=topic, status=receipt["status"],
                                    leads=len(leads), top_belief=top, seconds=seconds))
    recovered = sum(1 for r in log["runs"] if r["leads"])
    log["summary"] = dict(topics=len(topics), recovered=recovered)
    (out / "runs.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
    print(f"reasoning recovery: {recovered}/{len(topics)} topics produced advisory leads")


if __name__ == "__main__":
    main()
