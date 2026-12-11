"""Diagnostic benchmark, not a claim of general long-context performance."""
import json
import random
import time
from cpu_llm.inference import InferenceRequest, PreparedInference
from cpu_llm.research_multihop import explore_inference, explore_symbolic

def test_scaling_report():
    report = []
    for edges, noise in [(2,0),(3,10),(5,100),(10,500),(20,1000),(20,9980)]:
        rows = [dict(document_id=f"support-{i}", chunk_text=f"Entity{i} is bigger than Entity{i+1}.") for i in range(edges)]
        rows += [dict(document_id=f"noise-{i}", chunk_text=f"Noise{i} is bigger than Other{i}.") for i in range(noise)]
        request = InferenceRequest("Entity0", "bigger_than", f"Entity{edges}", max_hops=10)
        for seed in range(3):
            shuffled = list(rows)
            random.Random(seed).shuffle(shuffled)
            for name, run in [
                ("original", lambda: dict(result=PreparedInference(shuffled).deduce(request), selected_ids=[r["document_id"] for r in shuffled])),
                ("graph", lambda: explore_inference(shuffled, request)),
                ("symbolic", lambda: explore_symbolic(shuffled, request)),
            ]:
                start = time.perf_counter()
                output = run()
                elapsed = (time.perf_counter()-start)*1000
                ids = set(output["selected_ids"])
                result = output["result"]
                report.append(dict(edges=edges, distractors=noise, seed=seed, method=name,
                    verdict=result["verdict"], proof_verified=result.get("proof_verified"),
                    selected=len(ids), evidence_recall=sum(f"support-{i}" in ids for i in range(edges))/edges,
                    elapsed_ms=elapsed))
    print("MULTIHOP_BENCHMARK="+json.dumps(report, sort_keys=True))
    assert len(report)==54
