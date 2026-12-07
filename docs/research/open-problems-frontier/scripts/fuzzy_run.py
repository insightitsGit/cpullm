"""Run the advisory fuzzy-logic / generic-conceptual recovery on the insufficient Frontier topics.

Reads out-combined/runs.json, takes every Frontier topic that returned insufficient_evidence or a
shortage, and runs cpu_llm.fuzzy_recovery.fuzzy_conceptual_recovery on each against the loaded tenant,
with the appliance's own sentence encoder. The deterministic Frontier result is left untouched; this
only reports what graded, conceptually-near leads a soft-matching pass would surface, so the effect is
visible. Nothing is promoted or written to the index.

usage: fuzzy_run.py RUNS.json OUTDIR NAMESPACE [--theta=0.55]
"""
import json
import pathlib
import sys
import time

import numpy as np

from cpu_llm.fuzzy_recovery import fuzzy_conceptual_recovery
from cpu_llm.pipeline import Appliance
from vectorprism.tensor_contract import PSMTensorContract as C


def dense_encoder(pipeline):
    """The pipeline tensor carries a 16-d non-semantic header; cosine must use the dense core [16:384] only."""
    raw = pipeline.encode_texts

    def encode(texts):
        vectors = np.asarray(raw(list(texts)), dtype=float)
        return vectors[:, C.DENSE_CORE.start:C.DENSE_CORE.end]

    return encode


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
        encode = dense_encoder(app.index.pipeline)
        log["chunks"] = len(rows)
        for problem, topic in topics:
            t0 = time.perf_counter()
            receipt = fuzzy_conceptual_recovery(topic, rows, encode, theta=theta)
            seconds = round(time.perf_counter() - t0, 1)
            (out / "receipts" / f"fuzzy-{problem}-{slug(topic)}.json").write_text(
                json.dumps(dict(problem=problem, topic=topic, seconds=seconds, receipt=receipt),
                           indent=1, ensure_ascii=False, default=str))
            leads = receipt.get("leads") or []
            top = leads[0]["confidence"] if leads else 0.0
            log["runs"].append(dict(problem=problem, topic=topic, status=receipt["status"],
                                    neighbourhood=receipt.get("neighbourhood_size", 0),
                                    leads=len(leads), top_confidence=top, seconds=seconds))
            print("fuzzy", problem, "|", topic, "|", receipt["status"], "leads", len(leads),
                  "top", round(top, 3), seconds, flush=True)
    recovered = [r for r in log["runs"] if r["leads"]]
    log["summary"] = dict(topics=len(topics), with_advisory_leads=len(recovered),
                          still_empty=len(topics) - len(recovered),
                          index_writes=0, promotions=0)
    (out / "runs.json").write_text(json.dumps(log, indent=1, ensure_ascii=False, default=str))
    print("SUMMARY", json.dumps(log["summary"]), flush=True)


if __name__ == "__main__":
    main()
