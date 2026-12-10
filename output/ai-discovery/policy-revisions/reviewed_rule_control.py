"""Run PrismThinker's policy head on three manually reviewed benchmark cases."""
import json
from collections import Counter
from pathlib import Path

from prismthinker.core.schemas import FactValue, Hypothesis, PolicyRule, ReasoningContext
from prismthinker.evaluators.policy import PolicyEvaluator

from run_conditionalqa import text_line


ROOT = Path(__file__).resolve().parent
# The predicates encode the benchmark policy snapshots, scoped to these three
# reviewed scenarios. They are not general rules for the underlying domains.
REVIEWED = (
    ("dev-132", "no", "prohibition", "fact.owned_before_business_use == true",
     (5,), {"owned_before_business_use": True}, None),
    ("dev-136", "yes", "obligation", "fact.registered_before_reference_date == false",
     (48, 49), {"registered_before_reference_date": False}, None),
    ("dev-224", "conditional", "obligation", "fact.meets_general_binding_rules == false",
     (11,), {}, "meets_general_binding_rules"),
)


def main():
    questions = {row["id"]: row for row in json.loads((ROOT / "conditionalqa-dev.json").read_text(encoding="utf-8"))}
    docs = {row["url"]: row["contents"] for row in
            json.loads((ROOT / "conditionalqa-documents.json").read_text(encoding="utf-8"))}
    evaluator = PolicyEvaluator()
    results = []
    for case_id, expected, modality, predicate, line_ids, facts, unknown in REVIEWED:
        row = questions[case_id]
        clauses = [dict(line=i, quote=text_line(docs[row["url"]][i - 1])) for i in line_ids]
        hypothesis = Hypothesis(id=case_id, statement=row["question"])
        rule = PolicyRule(id=f"{case_id}-reviewed", modality=modality, predicate=predicate,
                          severity="block", text=" ".join(clause["quote"] for clause in clauses))

        def evaluate(values):
            context = ReasoningContext(query=row["question"], policy_rules=[rule], structured_facts={
                key: FactValue(key=key, value=value) for key, value in values.items()
            })
            return evaluator.evaluate(context, hypothesis).model_dump(mode="json")

        initial = evaluate(facts)
        branches = {str(value): evaluate({**facts, unknown: value}) for value in (False, True)} if unknown else {}
        if initial["verdict"] == "undetermined" and {r["verdict"] for r in branches.values()} == {"approve", "reject"}:
            outcome = "conditional"
        else:
            outcome = {"approve": "yes", "reject": "no"}.get(initial["verdict"], "insufficient")
        results.append(dict(id=case_id, expected=expected, outcome=outcome, policy=row["url"], clauses=clauses,
                            facts=facts, unresolved_fact=unknown, initial=initial, branches=branches))
    (ROOT / "reviewed-rule-control-results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(Counter((row["expected"], row["outcome"]) for row in results))


if __name__ == "__main__":
    main()
