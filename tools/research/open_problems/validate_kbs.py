"""Validate the stored knowledge base for each AI-domain Frontier run.

Diagnoses why some phenomena produced 0 hypotheses: grades each KB for extraction
damage, reference/table noise, duplicates, topic coverage, and — the decisive
metric — how many relations the Frontier reader can actually extract.

Read-only. Opens each Appliance at its committed state_dir and calls validate_kb.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from cpu_llm.pipeline import Appliance

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "output" / "open_problems"

# dir suffix (after "frontier_") -> whether it produced a grokking-quality testable lead
TOPICS = {
    "grokking": "baseline (empirical finding)",
    "double_descent": "partial",
    "sharpness": "partial (1 weak testable)",
    "neural_collapse": "0 hypotheses",
    "edge_of_stability": "0 hypotheses",
    "superposition": "0 hypotheses",
    "within-class_variability": "0 scoped edges",
    "polysemanticity": "0 hypotheses",
}


def derive(dir_suffix: str) -> tuple[str, str, Path]:
    topic = dir_suffix.replace("_", " ")
    ns = "frontier_" + topic.replace(" ", "")[:24]
    state_dir = BASE / f"frontier_{dir_suffix}" / "state"
    return topic, ns, state_dir


def main() -> None:
    out = {}
    for suffix, label in TOPICS.items():
        topic, ns, state_dir = derive(suffix)
        if not state_dir.exists():
            print(f"[skip] {suffix}: no state dir at {state_dir}")
            continue
        print(f"\n===== {suffix}  ({label}) =====")
        print(f"  namespace={ns}  topic={topic!r}")
        try:
            with Appliance(namespace=ns, state_dir=str(state_dir)) as app:
                report = app.validate_kb(topic)
        except Exception as exc:  # noqa: BLE001
            print(f"  ERROR: {type(exc).__name__}: {exc}")
            out[suffix] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        er = report["engine_readiness"]
        summary = {
            "label": label,
            "grade": report["grade"],
            "documents_checked": report["documents_checked"],
            "chunks_checked": report["chunks_checked"],
            "clean_chunk_share": report["clean_chunk_share"],
            "relations": er["relations"],
            "weak_relation_share": er["weak_relation_share"],
            "topic_document_share": er["topic_document_share"],
            "verdicts": report["verdicts"],
            "issues": report["issues"],
            "advice": report["advice"],
        }
        out[suffix] = summary
        print(f"  grade={summary['grade']}  docs={summary['documents_checked']}  "
              f"chunks={summary['chunks_checked']}  clean={summary['clean_chunk_share']}")
        print(f"  relations={summary['relations']}  weak_share={summary['weak_relation_share']}  "
              f"topic_doc_share={summary['topic_document_share']}")
        print(f"  verdicts={summary['verdicts']}")
        if summary["advice"]:
            for a in summary["advice"]:
                print(f"    - {a}")

    dest = BASE / "KB_VALIDATION.json"
    dest.write_text(json.dumps(out, indent=2))
    print(f"\nwrote {dest}")


if __name__ == "__main__":
    sys.exit(main())
