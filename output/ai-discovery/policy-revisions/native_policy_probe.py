"""Measure native policy retrieval, Thinker traces, and typed-rule execution."""
import json
from collections import Counter
from pathlib import Path
from uuid import uuid4

from cpu_llm.access import CallerContext
from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance
from prismthinker.core.schemas import FactValue, Hypothesis, PolicyRule, ReasoningContext
from prismthinker.evaluators.policy import PolicyEvaluator

from run_conditionalqa import text_line


ROOT = Path(__file__).resolve().parent


def blocks(lines, limit=850):
    buffer = ""
    for line in filter(None, map(text_line, lines)):
        if buffer and len(buffer) + len(line) > limit:
            yield buffer
            buffer = ""
        buffer = f"{buffer}\n{line}" if buffer else line
    if buffer:
        yield buffer


def normalized(text):
    return " ".join(text_line(text).casefold().split())


def evidence_coverage(rows, gold):
    hit_texts = [normalized(row.get("chunk_text") or row.get("text") or "") for row in rows]
    return [span for span in gold if any(span in text for text in hit_texts)]


def structured_control():
    predicates = {
        "R1": "fact.category == electronics and fact.purchase_day < 0 and fact.elapsed > 30",
        "R2": "fact.category == electronics and fact.purchase_day >= 0 and fact.replacement == false and fact.elapsed > 14",
        "R3": "fact.category == electronics and fact.purchase_day >= 0 and fact.replacement == true and fact.elapsed > 30",
        "R4": "fact.category == clothing and fact.elapsed > 30",
    }
    rules = [PolicyRule(id=key, predicate=predicate, modality="prohibition", severity="block")
             for key, predicate in predicates.items()]
    cases = (
        ("old-rule", "electronics", -1, 20, False, "yes"),
        ("revised-rule", "electronics", 0, 20, False, "no"),
        ("exception", "electronics", 0, 20, True, "yes"),
        ("unaffected", "clothing", 0, 20, None, "yes"),
        ("boundary", "electronics", 0, 14, False, "yes"),
        ("material-missing-fact", "electronics", 0, 20, None, "clarify"),
        ("immaterial-missing-fact", "electronics", 0, 10, None, "yes"),
        ("exception-deadline", "electronics", 0, 30, None, "clarify"),
        ("past-both-deadlines", "electronics", 0, 31, None, "no"),
    )
    hypothesis = Hypothesis(id="return", statement="The synthetic return is allowed.")
    evaluator = PolicyEvaluator()
    results = []
    for name, category, purchase_day, elapsed, replacement, expected in cases:
        facts = dict(category=category, purchase_day=purchase_day, elapsed=elapsed)
        values = (False, True) if replacement is None else (replacement,)
        branches = {}
        for value in values:
            branch_facts = {key: FactValue(key=key, value=item)
                            for key, item in {**facts, "replacement": value}.items()}
            context = ReasoningContext(query=hypothesis.statement, policy_rules=rules,
                                       structured_facts=branch_facts)
            branches[str(value)] = evaluator.evaluate(context, hypothesis).model_dump(mode="json")
        outcomes = {branch["verdict"] for branch in branches.values()}
        if len(outcomes) == 1:
            outcome = {"approve": "yes", "reject": "no"}.get(outcomes.pop(), "insufficient")
        else:
            outcome = "clarify" if outcomes == {"approve", "reject"} else "insufficient"
        results.append(dict(case=name, expected=expected, outcome=outcome, branches=branches))
    return results


def main():
    run = json.loads((ROOT / "conditionalqa-revision-results.json").read_text(encoding="utf-8"))
    questions = {row["id"]: row for row in json.loads((ROOT / "conditionalqa-dev.json").read_text(encoding="utf-8"))}
    documents = {row["url"]: row for row in json.loads((ROOT / "conditionalqa-documents.json").read_text(encoding="utf-8"))}
    names = {url: f"approved-policy-{i}" for i, url in enumerate(sorted({r["policy"] for r in run["cases"]}), 1)}
    namespace = f"native-policy-{uuid4().hex[:10]}"
    receipt = {"namespace": namespace, "sources": names, "structured_control": structured_control(), "cases": []}
    destination = ROOT / "native-policy-probe-results.json"
    with Appliance(namespace=namespace, state_dir=ROOT / "state") as app:
        app.ingest([SourceDocument(name, tuple(blocks(documents[url]["contents"]))) for url, name in names.items()])
        for i, case in enumerate(run["cases"], 1):
            row = questions[case["id"]]
            url = case["policy"]
            allowed = frozenset({names[url] + "-p"})
            caller = CallerContext.make(app.tenant_id, "policy-benchmark", allowed)
            question = row["question"].rstrip(" ?")
            dense = app.index.search_allowed(f"{row['question']} {row['scenario']}", allowed, top_k=5)
            # Turn facts are placed before the one interrogative to keep them in the query.
            prompt = f"{row['scenario'].rstrip('.!?')}; {question[0].lower()}{question[1:]}?"
            reply = app.ask(prompt, caller=caller, session_id=case["id"])
            related = reply.get("related") or []
            gold = list(dict.fromkeys(normalized(span) for span in row["evidences"] if normalized(span)))
            receipt["cases"].append(dict(
                id=case["id"], policy=url, expected=case["expected"], gold_spans=gold,
                dense_hit_spans=evidence_coverage(dense, gold),
                thinker_input_hit_spans=evidence_coverage(related, gold),
                dense=dense, reply=reply,
            ))
            destination.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            print(f"{i}/{len(run['cases'])} {case['id']} {reply.get('answer_status') or reply.get('status')}", flush=True)
    print("Statuses:", Counter(item["reply"].get("answer_status") or item["reply"].get("status")
                               for item in receipt["cases"]))
    print("Typed rules:", sum(row["outcome"] == row["expected"] for row in receipt["structured_control"]))


if __name__ == "__main__":
    main()
