import json
import random
import time
from sklearn.feature_extraction.text import TfidfVectorizer
from cpu_llm.inference import InferenceRequest, PreparedInference
from cpu_llm.research_multihop import explore_inference

def test_matched_budget():
    report = []
    for edges in (3,5,10,20):
        for seed in range(5):
            rng = random.Random(seed)
            labels = rng.sample(range(10000,99999), edges+1)
            names = [f"Entity{x}" for x in labels]
            rows = [dict(document_id=f"support-{i}",chunk_text=f"{names[i]} is bigger than {names[i+1]}.") for i in range(edges)]
            rows += [dict(document_id=f"noise-{i}",chunk_text=f"Noise{i} is bigger than Other{i}.") for i in range(100)]
            rng.shuffle(rows)
            request = InferenceRequest(names[0],"bigger_than",names[-1],max_hops=10)
            start = time.perf_counter()
            vectorizer = TfidfVectorizer()
            matrix = vectorizer.fit_transform([r["chunk_text"] for r in rows])
            query = vectorizer.transform([f"Is {names[0]} bigger than {names[-1]}?"])
            scores = (matrix @ query.T).toarray().ravel()
            chosen = sorted(range(len(rows)),key=lambda i:(-scores[i],rows[i]["document_id"]))[:edges]
            selected = [rows[i] for i in chosen]
            baseline = PreparedInference(selected).deduce(request)
            baseline_ms = (time.perf_counter()-start)*1000
            start = time.perf_counter()
            graph = explore_inference(rows,request)
            graph_ms = (time.perf_counter()-start)*1000
            for method, ids, result, elapsed in [
                ("tfidf",[r["document_id"] for r in selected],baseline,baseline_ms),
                ("graph",graph["selected_ids"],graph["result"],graph_ms)]:
                assert len(ids)<=edges
                report.append(dict(edges=edges,seed=seed,method=method,selected=len(ids),
                    recall=sum(f"support-{i}" in ids for i in range(edges))/edges,
                    verdict=result["verdict"],elapsed_ms=elapsed))
    print("MATCHED_RETRIEVAL="+json.dumps(report,sort_keys=True))
    assert len(report)==40
