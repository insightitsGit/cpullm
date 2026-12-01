"""Run a cited electricity discovery pass in an isolated CPU-LLM namespace."""
import json
from pathlib import Path
import sys
from uuid import uuid4

from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance
from cpu_llm.results import require_complete

ROOT = Path(__file__).resolve().parent


def save(name, result):
    suffix = "-dispatch" if len(sys.argv) > 1 else ""
    (ROOT / f"{name}{suffix}.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if isinstance(result, dict):
        print(name, result.get("answer_status"), flush=True)


def main():
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    if len(sys.argv) > 1:
        sources.extend(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    documents = [
        SourceDocument(title, (f"{summary} Publisher source: {url}",))
        for title, url, summary in sources
    ]
    session = uuid4().hex
    namespace = f"electricity-discovery-{session[:12]}"
    with Appliance(namespace=namespace, state_dir=str(ROOT / "state")) as app:
        app.ingest(documents)
        frontier = app.ask(
            "Frontier: electricity generation from solar, wind, hydropower and geothermal resources, "
            "with opportunities in existing reservoirs, co-produced fluids and grid flexibility.",
            frontier={"screen": True},
            session_id=session,
        )
        save("frontier", frontier)
        require_complete(frontier)
        hypotheses = (frontier.get("frontier") or {}).get("hypotheses", [])
        if hypotheses and len(sys.argv) == 1:
            deepen = app.ask("Deepen idea 1", session_id=session)
        else:
            deepen = app.ask(
                "Check this hypothesis: Floating photovoltaic generation may reduce electricity "
                "delivery shortfalls through flexible hydropower dispatch.",
                session_id=session,
            )
        save("deepen", deepen)
        require_complete(deepen)


if __name__ == "__main__":
    main()
