"""Paired Qwen evaluation on real ConditionalQA policy documents."""
import argparse
import hashlib
import html
import itertools
import json
import random
import re
import urllib.request
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
LABELS = ("yes", "no", "conditional", "insufficient")
SEED = 1733
COMMON = (
    "Use only the policy document and scenario. Decide yes or no when the outcome is determined. "
    "Use conditional when the answer depends on a missing scenario fact; state the condition. "
    "Use insufficient when the policy does not provide a usable rule. Cite numbered policy lines."
)
DIRECT = 'Return one JSON object: {"label":"yes|no|conditional|insufficient","lines":[1],"condition":""}.'
STRUCTURED = (
    'Return one JSON object: {"facts":{"a":"true|false|unknown"},'
    '"rules":[{"answer":"yes|no","requires":{"a":true},"lines":[1]}],"condition":""}. '
    "Give the relevant predicates, marking a predicate unknown if the scenario does not resolve it. "
    "Each rule is one sufficient conjunction. Use separate rules for alternatives. "
    "Include rules for both outcomes when the cited policy supports them, including exceptions. "
    "An empty requires object means an unconditional rule. No applicable policy means no rules. "
    "In condition, state any missing fact that changes the answer."
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def label(row):
    if row["not_answerable"]:
        return "insufficient"
    answers = {(answer.strip().casefold(), bool(conditions)) for answer, conditions in row["answers"]}
    if len(answers) == 1:
        answer, conditional = answers.pop()
        if answer in {"yes", "no"}:
            return "conditional" if conditional else answer
    return None


def text_line(line):
    return html.unescape(re.sub(r"<[^>]*>", "", line)).strip()


def sample_cases(questions, documents, limit):
    rng = random.Random(SEED)
    pools = {key: [] for key in LABELS}
    for row in questions:
        expected = label(row)
        lines = [text_line(line) for line in documents[row["url"]]]
        if expected and len(" ".join(lines)) <= 23_000:
            pools[expected].append((row, lines))
    for pool in pools.values():
        rng.shuffle(pool)
    chosen = []
    per_doc = Counter()
    for pool in itertools.cycle(pools.values()):
        if len(chosen) >= limit or not any(pools.values()):
            break
        while pool:
            row, lines = pool.pop()
            if per_doc[row["url"]] < 3:
                per_doc[row["url"]] += 1
                chosen.append((row, lines))
                break
    return chosen


def call(endpoint, prompt):
    body = {
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 768, "temperature": 0, "seed": SEED,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(endpoint, json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as response:
        raw = json.load(response)["choices"][0]
    try:
        result = json.loads(raw["message"]["content"])
        if not isinstance(result, dict):
            raise ValueError("Expected a JSON object")
    except (TypeError, ValueError):
        result = {}
    return result, raw


def cited(lines, document):
    return isinstance(lines, list) and bool(lines) and all(
        type(line) is int and 1 <= line <= len(document) and document[line - 1] for line in lines
    )


def evaluate_rules(output, document):
    facts, rules = output.get("facts"), output.get("rules")
    if not isinstance(facts, dict) or not isinstance(rules, list):
        raise ValueError("Missing facts or rules")
    allowed = {"true", "false", "unknown"}
    if any(not isinstance(value, str) or value not in allowed for value in facts.values()):
        raise ValueError("Invalid fact")
    unknown = [key for key, value in facts.items() if value == "unknown"]
    if len(unknown) > 10:
        raise ValueError("Too many unresolved facts")
    for rule in rules:
        requirements = rule.get("requires")
        if (rule.get("answer") not in {"yes", "no"} or not isinstance(requirements, dict)
                or any(key not in facts or type(value) is not bool for key, value in requirements.items())
                or not cited(rule.get("lines"), document)):
            raise ValueError("Invalid or uncited rule")
    fixed = {key: value == "true" for key, value in facts.items() if value != "unknown"}
    possible = set()
    for values in itertools.product((False, True), repeat=len(unknown)):
        world = fixed | dict(zip(unknown, values))
        active = {rule["answer"] for rule in rules
                  if all(world[key] == value for key, value in rule["requires"].items())}
        possible.add(next(iter(active)) if len(active) == 1 else "insufficient")
    return possible.pop() if len(possible) == 1 else "conditional"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8096/v1/chat/completions")
    parser.add_argument("--cases", type=int, default=48)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    qfile, dfile = (ROOT / f"conditionalqa-{name}.json" for name in ("dev", "documents"))
    questions, documents = (json.loads(path.read_text(encoding="utf-8")) for path in (qfile, dfile))
    sampled = sample_cases(questions, {row["url"]: row["contents"] for row in documents}, args.cases)
    receipt = {"seed": SEED, "model": args.model.name, "hashes": {
        path.name: sha(path) for path in (qfile, dfile, args.model, Path(__file__))
    }, "case_ids": [row["id"] for row, _ in sampled], "cases": []}
    for index, (row, lines) in enumerate(sampled, 1):
        numbered = "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1) if line)
        prompt = f"{COMMON}\nPolicy:\n{numbered}\nScenario: {row['scenario']}\nQuestion: {row['question']}\n"
        direct, raw_direct = call(args.endpoint, prompt + DIRECT)
        structured, raw_structured = call(args.endpoint, prompt + STRUCTURED)
        direct_label = direct.get("label")
        if direct_label not in LABELS:
            direct_label = "invalid"
        try:
            hybrid_label = evaluate_rules(structured, lines)
        except (AttributeError, TypeError, ValueError):
            hybrid_label = "invalid"
        receipt["cases"].append({
            "id": row["id"], "policy": row["url"], "expected": label(row),
            "direct": direct_label, "hybrid": hybrid_label, "direct_receipt": raw_direct,
            "hybrid_receipt": raw_structured, "direct_cites_existing_lines": cited(direct.get("lines"), lines),
        })
        args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(f"{index}/{len(sampled)} {row['id']}", flush=True)
    print(json.dumps({arm: sum(c[arm] == c["expected"] for c in receipt["cases"])
                      for arm in ("direct", "hybrid")}))


if __name__ == "__main__":
    main()
