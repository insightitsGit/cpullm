"""Check Discovery Synthesis on two scoped cases from the fresh replay."""
import json
from pathlib import Path

from cpu_llm.access import CallerContext
from cpu_llm.pipeline import Appliance


ROOT = Path(__file__).resolve().parent


def main():
    replay = json.loads((ROOT / "fresh-verifier-cpu-replay-staged.json").read_text(encoding="utf8"))
    namespace = replay["namespace"]
    results = []
    with Appliance(namespace=namespace, state_dir=ROOT / namespace) as app:
        topics = {
            "birth-01": "Emma Bull and Virginia Woolf birth dates and birth order",
            "clarification-05": "whether sending an appeal through the portal establishes appeal submission",
        }
        for source, topic in topics.items():
            caller = CallerContext.make(app.tenant_id, "fresh-synthesis", {source + "-p"})
            reply = app.ask(f"Synthesize: {topic}.", caller=caller,
                            orchestration={"mode": "research", "max_seconds": 30})
            results.append({"id": source, "topic": topic, "reply": reply})
            receipt = reply.get("discovery_synthesis") or {}
            print(source, reply.get("answer_status"), receipt.get("stop_reason"),
                  len(receipt.get("hypotheses", [])), flush=True)
    (ROOT / "fresh-synthesis-replay.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
