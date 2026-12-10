"""Run the CPU-only discovery routes on a scoped policy authoring corpus."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

from cpu_llm.documents import SourceDocument
from cpu_llm.frontier import FrontierLimits
from cpu_llm.pipeline import Appliance


ROOT = Path(__file__).resolve().parent
TOPIC = "counterexamples and reviewer effort in policy rule extraction"
FOCUSES = ("scenario witnesses", "source span verification", "reviewer effort", "policy publication")
QUESTION = (
    "How could counterexamples reduce review of LLM-extracted policy rules while preserving "
    "correct decisions on unseen exceptions, polarity, and numeric boundaries? "
    "Separate rule execution failures, unsupported citations, and missing source obligations."
)
PROPOSED_LEADS = {
    "exception-coverage": "Source-derived scenario witnesses may increase draft defect detection through exception coverage.",
    "review-prioritization": "Counterexample-guided review may reduce reviewer effort through review prioritization.",
}


def review(namespace):
    output = ROOT / namespace
    with Appliance(namespace=namespace, state_dir=output / "state") as app:
        for name, hypothesis in PROPOSED_LEADS.items():
            receipt = app.ask(f"Check this hypothesis: {hypothesis}")
            (output / f"deepen-{name}.json").write_text(
                json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            print(name, receipt.get("answer_status"), flush=True)


def main():
    namespace = "policy-ingestion-discovery-" + uuid4().hex[:8]
    output = ROOT / namespace
    output.mkdir()

    def save(name, receipt):
        (output / f"{name}.json").write_text(
            json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(name, receipt.get("answer_status", receipt.get("status", receipt.get("grade"))), flush=True)

    corpus = json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))
    sources = [
        SourceDocument(slug, (f"{body} Source: {reference}",))
        for slug, reference, body in corpus
    ]
    print(output, flush=True)
    with Appliance(namespace=namespace, state_dir=output / "state") as app:
        app.ingest(sources)
        save("kb-validation", app.validate_kb(TOPIC))
        for screen in (True, False):
            name = "frontier-screened" if screen else "frontier-exploratory"
            save(name, app.ask(QUESTION, frontier={
                "topic": TOPIC, "screen": screen, "limits": {"max_seconds": 20},
            }, session_id=name))
        for topic in ("policy publication", "structural validity", "policy coverage"):
            save("frontier-" + topic.replace(" ", "-"), app.ask(QUESTION, frontier={
                "topic": topic, "screen": True, "limits": {"max_seconds": 15},
            }))
        for topic in (TOPIC, *FOCUSES):
            save("conceptual-" + topic.replace(" ", "-"), app.conceptual_frontier(
                topic, limits=FrontierLimits(max_candidates=3000, max_edges=256,
                                             max_results=8, min_results=1, max_seconds=15)
            ))
        save("discovery-synthesis", app.ask(
            f"Synthesize: {TOPIC}.",
            orchestration={"mode": "research", "max_seconds": 60},
        ))
        save("research", app.ask(f"Research {TOPIC}"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", choices=[
        path.name for path in ROOT.glob("policy-ingestion-discovery-*") if (path / "kb-validation.json").is_file()
    ])
    options = parser.parse_args()
    if options.review:
        review(options.review)
    else:
        main()
