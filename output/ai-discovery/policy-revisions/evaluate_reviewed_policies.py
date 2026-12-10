"""Run audited policy records through the CPU-only evaluator under three evidence budgets."""
import itertools
import json
from collections import Counter
from pathlib import Path

from cpu_llm.documents import SourceDocument, chunks_for
from prismthinker.core.schemas import FactValue, Hypothesis, PolicyRule, ReasoningContext
from prismthinker.evaluators.policy import PolicyEvaluator

from cpu_only_policy_replay import bind_clauses, replay_sources
from native_policy_probe import blocks
from run_conditionalqa import text_line


ROOT = Path(__file__).resolve().parent


def execute(case, question, review, evidence):
    if not review.get("predicate"):
        return {"decision": "insufficient", "reason": "source_or_case_does_not_settle_question"}
    hypothesis = Hypothesis(id=case, statement=question)
    rule = PolicyRule(id=f"{case}-reviewed", predicate=review["predicate"], modality="obligation",
                      severity="block", text=" ".join(item["quote"] for item in evidence))
    unknown = {name: [False, True] for name in review.get("unknown", [])}
    unknown.update(review.get("unknown_values", {}))
    evaluator = PolicyEvaluator()
    branches = []
    for assignment in itertools.product(*unknown.values()):
        values = {**review["facts"], **dict(zip(unknown, assignment))}
        context = ReasoningContext(query=question, policy_rules=[rule], structured_facts={
            key: FactValue(key=key, value=value) for key, value in values.items()
        })
        branch = evaluator.evaluate(context, hypothesis)
        branches.append({"assignment": dict(zip(unknown, assignment)), "verdict": branch.verdict.value})
    verdicts = {row["verdict"] for row in branches}
    if verdicts == {"approve", "reject"}:
        decision = "conditional"
    elif len(verdicts) == 1:
        decision = {"approve": "yes", "reject": "no"}.get(verdicts.pop(), "insufficient")
    else:
        decision = "insufficient"
    return {"decision": decision, "evidence": evidence, "branches": branches}


def evaluate(case, question, review, clauses, chunks, scope):
    evidence = bind_clauses(clauses, chunks, scope)
    if not replay_sources(evidence, chunks, scope):
        return {"decision": "insufficient", "reason": "reviewed_source_span_missing"}
    return execute(case, question, review, evidence)


def adjacent_hits(hits, catalog):
    positions = {row["document_id"]: index for index, row in enumerate(catalog)}
    indices = set()
    for hit in hits:
        index = positions[hit["document_id"]]
        if hit["chunk_text"] != catalog[index]["chunk_text"]:
            raise ValueError(f"Snapshot mismatch for {hit['document_id']}")
        indices.update(range(max(0, index - 1), min(len(catalog), index + 2)))
    return [catalog[index] for index in sorted(indices)]


def main():
    native = json.loads((ROOT / "native-policy-probe-results.json").read_text(encoding="utf-8"))
    reviews = json.loads((ROOT / "reviewed-policy-fixtures.json").read_text(encoding="utf-8"))
    questions = {row["id"]: row for row in json.loads((ROOT / "conditionalqa-dev.json").read_text(encoding="utf-8"))}
    docs = {row["url"]: row["contents"] for row in
            json.loads((ROOT / "conditionalqa-documents.json").read_text(encoding="utf-8"))}
    if set(reviews) != {case["id"] for case in native["cases"]}:
        raise ValueError("Reviewed cases do not match the frozen evaluation")
    rows = []
    for case in native["cases"]:
        cid = case["id"]
        row = questions[cid]
        review = reviews[cid]
        name = native["sources"][case["policy"]]
        scope = {name + "-p"}
        archived = docs[case["policy"]]
        clauses = [text_line(archived[n - 1]) for n in review["lines"]]
        catalog = [dict(document_id=key, chunk_text=chunk)
                   for key, chunk in chunks_for(SourceDocument(name, tuple(blocks(archived))))]
        options = {"scoped_top5": case["dense"], "adjacent_chunks": adjacent_hits(case["dense"], catalog),
                   "document_control": catalog}
        results = {mode: evaluate(cid, row["question"], review, clauses, chunks, scope)
                   for mode, chunks in options.items()}
        rows.append(dict(id=cid, expected=case["expected"], review=review, results=results))
    summary = {}
    for mode in ("scoped_top5", "adjacent_chunks", "document_control"):
        summary[mode] = {
            "correct": sum(row["results"][mode]["decision"] == row["expected"] for row in rows),
            "decision_counts": dict(Counter(row["results"][mode]["decision"] for row in rows)),
            "missing_spans": sum(row["results"][mode].get("reason") == "reviewed_source_span_missing" for row in rows),
        }
    result = {"cases": rows, "summary": summary}
    (ROOT / "reviewed-policy-evaluation-results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
