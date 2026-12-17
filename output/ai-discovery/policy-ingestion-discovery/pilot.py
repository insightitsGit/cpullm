"""Compare two equal-budget ways to select review cases on frozen synthetic policies."""
import argparse
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
from random import Random
from time import monotonic
from urllib.request import Request, urlopen

from cpu_llm.policy_ingestion import _check_witnesses, _compile_rules, llm_policy_extractor
from cpu_llm.policy_node import PolicyFormatError, evaluate_policy

from heldout_policies import POLICIES


ROOT = Path(__file__).resolve().parent
ENDPOINT = f"http://127.0.0.1:{int(os.environ.get('POLICY_REVIEW_MODEL_PORT', '8097'))}/v1"
WITNESS_BUDGET = 4


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def object_schema(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def array_schema(items, minimum, maximum):
    return {"type": "array", "items": items, "minItems": minimum, "maxItems": maximum}


def complete(prompt, schema, budget):
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0, "seed": 1701, "max_tokens": budget,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_schema", "schema": schema},
    }
    request = Request(f"{ENDPOINT}/chat/completions", json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    started = monotonic()
    with urlopen(request, timeout=150) as response:
        data = json.load(response)
    choice = data["choices"][0]
    return {"prompt": prompt, "raw": choice["message"]["content"], "stop": choice["finish_reason"],
            "usage": data.get("usage"), "elapsed_seconds": round(monotonic() - started, 3)}


def freeze():
    policies = []
    for slug, facts, text, reference in POLICIES:
        worlds = [
            {"id": "".join(str(int(value)) for value in values),
             "facts": dict(zip(facts, values, strict=True)), "expected": reference(*values)}
            for values in product((False, True), repeat=len(facts))
        ]
        Random(f"frozen-policy-review-v1:{slug}").shuffle(worlds)
        policies.append({"id": slug, "facts": facts, "clauses": text,
                         "review_pool": worlds[:8], "blind_holdout": worlds[8:]})
    return policies


def public_policy(policy):
    return json.dumps({"clauses": dict(enumerate(policy["clauses"], 1)),
                       "facts": policy["facts"]}, ensure_ascii=False)


def source_selection(policy):
    ids = [world["id"] for world in policy["review_pool"]]
    schema = object_schema(cases=array_schema({"enum": ids}, WITNESS_BUDGET, WITNESS_BUDGET))
    candidates = {world["id"]: world["facts"] for world in policy["review_pool"]}
    prompt = ("Select four distinct scenario IDs that would be most informative in a review of rules drafted "
              "from this policy. Prioritize cases that test an exception overriding a general rule, "
              "requirements that interact, or whether the policy is silent. Select cases only. "
              "You do not have the draft or the outcomes. Return only JSON.\n"
              f"Policy: {public_policy(policy)}\nEligible scenarios: {json.dumps(candidates)}")
    call = complete(prompt, schema, 160)
    selected = json.loads(call["raw"])["cases"]
    if len(selected) != WITNESS_BUDGET or len(set(selected)) != WITNESS_BUDGET or not set(selected) <= set(ids):
        raise ValueError("Source selector did not return four distinct eligible case IDs")
    return call, selected


def generate_draft(policy, *, flat=False):
    rows = [{"document_id": f"{policy['id']}-p{index:04d}", "chunk_text": clause}
            for index, clause in enumerate(policy["clauses"], 1)]
    clause_ids = {"enum": list(range(1, len(rows) + 1))}
    rule_ids = {"enum": [f"r{index}" for index in range(1, 9)]}
    term = object_schema(fact={"enum": policy["facts"]}, value={"type": "boolean"})
    schema = object_schema(rules=array_schema(object_schema(
        id=rule_ids, outcome={"enum": ["allow", "deny"]},
        overrides={"type": "null"} if flat else {"anyOf": [rule_ids, {"type": "null"}]},
        conditions=array_schema(array_schema(term, 0, len(policy["facts"])), 1, 16),
        evidence=array_schema(clause_ids, 1, len(rows)),
    ), 1, 8))
    prompt = ("Draft executable Boolean rules for the supplied policy. Use the listed fact names. "
              "Each condition is an OR of groups; each group is an AND of fact/value objects. "
              "Use conditions=[[]] for an unconditional rule. Use overrides to specify a rule that an "
              "exception replaces. Cite the clause numbers that authorize each outcome. For cases the "
              "policy leaves open, leave them uncovered. Return only JSON.\n"
              f"Policy: {public_policy(policy)}")
    if flat:
        prompt += ("\nSet every overrides field to null. For exceptions, write mutually exclusive allow and deny "
                   "conditions. Include the scope of each exception in its fact conditions. Do not default a "
                   "case to deny or allow when the source leaves it open.")
    call = complete(prompt, schema, 1300)
    try:
        proposals = [
            {**rule, "evidence": [{"document_id": rows[index - 1]["document_id"], "quote": rows[index - 1]["chunk_text"]}
                                   for index in rule["evidence"]]}
            for rule in json.loads(call["raw"])["rules"]
        ]
        rules = llm_policy_extractor(lambda _: {"rules": proposals})({"chunks": rows})
        _, clauses, ancestors, _ = _compile_rules(policy["id"], rules, rows)
    except (ValueError, KeyError, TypeError, IndexError, PolicyFormatError) as exc:
        return call, None, str(exc)
    return call, (clauses, ancestors), None


def scenario(world, atoms):
    return "\n".join(f"{name} = {str(value).lower()}" for name, value in world["facts"].items() if name in atoms)


def draft_selection(pool, clauses, ancestors, atoms):
    features = {}
    for world in pool:
        branch, = evaluate_policy(clauses, ancestors, scenario(world, atoms))["branches"]
        features[world["id"]] = {("decision", branch["decision"]),
                                 *(("active", rule) for rule in branch["active_rules"]),
                                 *(("governing", rule) for rule in branch["governing_rules"])}
    seen, selected = set(), []
    for _ in range(WITNESS_BUDGET):
        best = max((key for key in features if key not in selected), key=lambda key: len(features[key] - seen))
        selected.append(best)
        seen.update(features[best])
    return selected


def check(worlds, clauses, ancestors, atoms):
    witnesses = [{"scenario": scenario(world, atoms), "expected": world["expected"]} for world in worlds]
    result = _check_witnesses(clauses, ancestors, witnesses)
    return {**result, "witnesses": [
        {**row, "id": world["id"], "source_facts": world["facts"]}
        for row, world in zip(result["witnesses"], worlds, strict=True)
    ]}


def summarize(records):
    valid = [r for r in records if r["compile_error"] is None]
    stats = {"drafts": len(records), "valid_drafts": len(valid),
             "holdout_defective": sum(not r["holdout"]["passed"] for r in valid)}
    for arm in ("random", "draft_only", "source_first"):
        assessed = [r for r in valid if arm in r["screening"]]
        counts = Counter()
        for record in assessed:
            flagged = not record["screening"][arm]["passed"]
            defective = not record["holdout"]["passed"]
            counts[("flagged" if flagged else "passed") + ("_holdout_defective" if defective else "_holdout_clean")] += 1
            counts["witness_failures"] += sum(w["actual"] != w["expected"] for w in record["screening"][arm]["witnesses"])
        stats[arm] = {"assessed": len(assessed), **dict(counts)}
    return stats


def score(record, policy, compiled, source_ids):
    if compiled is None:
        return
    clauses, ancestors = compiled
    atoms = {atom for rule in clauses.values() for group in rule.groups for atom, _ in group}
    pool = {world["id"]: world for world in policy["review_pool"]}
    selections = {"random": list(pool)[:WITNESS_BUDGET],
                  "draft_only": draft_selection(pool.values(), clauses, ancestors, atoms)}
    if source_ids is not None:
        selections["source_first"] = source_ids
    for arm, ids in selections.items():
        record["screening"][arm] = check([pool[key] for key in ids], clauses, ancestors, atoms)
    record["holdout"] = check(policy["blind_holdout"], clauses, ancestors, atoms)


def retry_invalid():
    original = json.loads((ROOT / "pilot-results.json").read_text(encoding="utf-8"))
    policies = json.loads((ROOT / "pilot-frozen-cases.json").read_text(encoding="utf-8"))
    by_id = {case["id"]: case for case in policies}
    output = ROOT / "pilot-format-retry-results.json"
    records = json.loads(output.read_text(encoding="utf-8"))["cases"] if output.exists() else []
    completed = {record["id"] for record in records}
    for initial in original["cases"]:
        if initial["compile_error"] is None or initial["id"] in completed:
            continue
        policy = by_id[initial["id"]]
        record = {"id": initial["id"], "initial_compile_error": initial["compile_error"], "screening": {}}
        call = initial.get("source_selector")
        source_ids = json.loads(call["raw"])["cases"] if call else None
        record["draft"], compiled, record["compile_error"] = generate_draft(policy, flat=True)
        score(record, policy, compiled, source_ids)
        records.append(record)
        save(output.name, {"model": original["model"], "summary": summarize(records), "cases": records})
        print(record["id"], record["compile_error"] or {
            arm: gate["passed"] for arm, gate in record["screening"].items()
        }, flush=True)
    print(json.dumps(summarize(records)), flush=True)


def main():
    policies = freeze()
    save("pilot-frozen-cases.json", policies)
    with urlopen(f"{ENDPOINT}/models", timeout=8) as response:
        models = json.load(response)
    # Record the model identity without persisting the host's absolute path.
    model = models["data"][0]["id"].replace("\\", "/").split("/")[-1]
    records = []
    for policy in policies:
        record = {"id": policy["id"], "screening": {}}
        try:
            record["source_selector"], source_ids = source_selection(policy)
        except ValueError as exc:
            source_ids = None
            record["source_selection_error"] = str(exc)
        record["draft"], compiled, record["compile_error"] = generate_draft(policy)
        score(record, policy, compiled, source_ids)
        records.append(record)
        save("pilot-results.json", {"model": model, "witness_budget": WITNESS_BUDGET,
                                    "summary": summarize(records), "cases": records})
        print(policy["id"], record["compile_error"] or {
            arm: gate["passed"] for arm, gate in record["screening"].items()
        }, flush=True)
    print(json.dumps(summarize(records)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry-invalid", action="store_true")
    if parser.parse_args().retry_invalid:
        retry_invalid()
    else:
        main()
