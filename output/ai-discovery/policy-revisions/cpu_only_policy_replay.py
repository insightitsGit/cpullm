"""CPU-only policy decision replay over scoped VectorPrism receipts."""
import hashlib
import json
from collections import Counter
from pathlib import Path

from cpu_llm.access import source_allowed
from cpu_llm.answering import situation_from_chunks
from cpu_llm.strict_evidence_engine import proof
from prismthinker.core.schemas import FactValue, Hypothesis, PolicyRule, ReasoningContext
from prismthinker.evaluators.policy import PolicyEvaluator

from reviewed_rule_control import REVIEWED
from run_conditionalqa import text_line


ROOT = Path(__file__).resolve().parent


def bind_clauses(clauses, chunks, scope):
    receipts = []
    for clause in clauses:
        candidates = [
            row for row in chunks if source_allowed(row["document_id"], scope)
            and clause and clause in row["chunk_text"]
        ]
        if not candidates:
            return []
        row = candidates[0]
        start = row["chunk_text"].index(clause)
        receipts.append({"source": proof(row), "quote": clause, "start": start, "end": start + len(clause)})
    return receipts


def replay_sources(receipts, chunks, scope):
    by_id = {row["document_id"]: row["chunk_text"] for row in chunks}
    for receipt in receipts:
        source = receipt["source"]
        chunk_id = source["document_id"]
        text = by_id.get(chunk_id)
        if (not source_allowed(chunk_id, scope) or text is None
                or hashlib.sha256(text.encode("utf-8")).hexdigest() != source["chunk_sha256"]
                or text[receipt["start"]:receipt["end"]] != receipt["quote"]):
            return False
    return bool(receipts)


def evaluate_reviewed(case_id, question, entry, lines, chunks, scope):
    _, _, modality, predicate, line_ids, facts, unknown = entry
    clauses = [text_line(lines[i - 1]) for i in line_ids]
    evidence = bind_clauses(clauses, chunks, scope)
    if not replay_sources(evidence, chunks, scope):
        return {"decision": "insufficient", "reason": "reviewed_clause_missing_or_out_of_scope"}
    rule = PolicyRule(id=f"{case_id}-reviewed", modality=modality, predicate=predicate,
                      severity="block", text=" ".join(clauses))
    hypothesis = Hypothesis(id=case_id, statement=question)
    evaluator = PolicyEvaluator()

    def run(values):
        context = ReasoningContext(query=question, policy_rules=[rule], structured_facts={
            key: FactValue(key=key, value=value) for key, value in values.items()
        })
        return evaluator.evaluate(context, hypothesis).model_dump(mode="json")

    first = run(facts)
    branches = {}
    if unknown and first["verdict"] == "undetermined":
        branches = {str(value): run({**facts, unknown: value}) for value in (False, True)}
    outcome = {"approve": "yes", "reject": "no"}.get(first["verdict"], "insufficient")
    if branches:
        outcomes = {branch["verdict"] for branch in branches.values()}
        if outcomes == {"approve", "reject"}:
            outcome = "conditional"
        elif len(outcomes) == 1:
            outcome = {"approve": "yes", "reject": "no"}.get(outcomes.pop(), "insufficient")
    return {"decision": outcome, "evidence": evidence, "policy_evaluation": first,
            "unresolved_fact": unknown, "branches": branches}


def main():
    # The optional FactBridge comparison is not needed by reviewed replay.
    from fact_bridge import PatternExtractor
    probe = json.loads((ROOT / "native-policy-probe-results.json").read_text(encoding="utf-8"))
    questions = {row["id"]: row for row in json.loads((ROOT / "conditionalqa-dev.json").read_text(encoding="utf-8"))}
    docs = {row["url"]: row["contents"] for row in
            json.loads((ROOT / "conditionalqa-documents.json").read_text(encoding="utf-8"))}
    reviewed = {row[0]: row for row in REVIEWED}
    results = []
    for case in probe["cases"]:
        cid = case["id"]
        row = questions[cid]
        scope = {probe["sources"][case["policy"]] + "-p"}
        chunks = [hit for hit in case["dense"] if source_allowed(hit["document_id"], scope)]
        native = situation_from_chunks(f"{row['question']} Scenario: {row['scenario']}",
                                       [hit["chunk_text"] for hit in chunks], extractor=PatternExtractor())
        if cid in reviewed:
            applied = evaluate_reviewed(cid, row["question"], reviewed[cid], docs[case["policy"]], chunks, scope)
        else:
            applied = {"decision": "insufficient", "reason": "no_reviewed_rule_representation"}
        results.append({"id": cid, "expected": case["expected"], "factbridge": native, "applied": applied})
    (ROOT / "cpu-only-policy-replay-results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("FactBridge", Counter((row["factbridge"] or {}).get("verdict", "NO_RESULT") for row in results))
    print("Reviewed rules", Counter((row["expected"], row["applied"]["decision"])
                                   for row in results if row["id"] in reviewed))
    print("Missing reviewed rules", sum(row["id"] not in reviewed for row in results))


if __name__ == "__main__":
    main()

