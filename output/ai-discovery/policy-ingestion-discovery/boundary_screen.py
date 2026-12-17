"""Test the boundary-pool hypothesis on the frozen pilot drafts.

The pool is built from the policy clauses and fact names only. Expected decisions
are read later, and only to score. For each exception clause, the screen keeps
one world just inside that clause and one world that flips the exception fact.
At most four worlds are run, in clause order. The same saved drafts are scored.
A screen flags a draft when one of those worlds disagrees with the coded reference.
A hidden error is a disagreement on one of the other twelve worlds.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from cpu_llm.policy_ingestion import _compile_rules, llm_policy_extractor  # noqa: E402
from cpu_llm.policy_node import evaluate_policy  # noqa: E402

from heldout_policies import POLICIES  # noqa: E402
from pilot import scenario  # noqa: E402


ROOT = Path(__file__).resolve().parent
BUDGET = 4
MARKERS = (
    "unless", "even if", "only when", "only while", "only for", "regardless",
    "must be denied", "always", "despite", "does not", "do not", "outside", "when",
)
NEGATION = re.compile(r"\b(?:not|no|without|outside)\b|\bun(?=[a-z])", re.I)


def folded(text):
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def fact_at(clause, fact):
    """Return the word index of a fact mention, or None. An un-prefixed word still matches."""
    words = folded(clause).split()
    wanted = folded(fact).split()
    for start in range(len(words)):
        cursor = start
        for token in wanted:
            while cursor < len(words) and words[cursor] in {"a", "an", "the", "is", "are", "be"}:
                cursor += 1
            if cursor >= len(words):
                break
            word = words[cursor]
            if word != token and not (word.startswith("un") and word[2:] == token):
                break
            cursor += 1
        else:
            return start
    return None


def negated(clause, fact):
    words = folded(clause).split()
    at = fact_at(clause, fact)
    if at is None:
        return False
    window = " ".join(words[max(0, at - 3):at + len(folded(fact).split())])
    return NEGATION.search(window) is not None


def exception_clauses(policy):
    found = []
    for index, clause in enumerate(policy["clauses"], 1):
        text = folded(clause)
        if not any(marker in text for marker in MARKERS):
            continue
        mentioned = [fact for fact in policy["facts"] if fact_at(clause, fact) is not None]
        if mentioned:
            positions = sorted(mentioned, key=lambda fact: fact_at(clause, fact))
            marker_at = min(text.find(marker) for marker in MARKERS if marker in text)
            after = [fact for fact in positions if clause.casefold().find(fact) >= marker_at]
            trigger = after[0] if after else positions[-1]
            found.append({"clause": index, "text": clause, "facts": positions, "trigger": trigger})
    return found


def world_id(facts, values):
    return "".join("1" if values[fact] else "0" for fact in facts)


def boundary_worlds(policy):
    """At most four worlds: inside then outside each exception, clause order. No expected labels."""
    selected = []
    notes = []
    for item in exception_clauses(policy):
        if len(selected) >= BUDGET:
            break
        base = {fact: False for fact in policy["facts"]}
        for fact in item["facts"]:
            if fact != item["trigger"]:
                base[fact] = not negated(item["text"], fact)
        inside = dict(base)
        inside[item["trigger"]] = not negated(item["text"], item["trigger"])
        outside = dict(inside)
        outside[item["trigger"]] = not inside[item["trigger"]]
        for side, values in (("inside", inside), ("outside", outside)):
            if len(selected) >= BUDGET:
                break
            ident = world_id(policy["facts"], values)
            if ident in {row["id"] for row in selected}:
                continue
            selected.append({"id": ident, "facts": values, "side": side, "clause": item["clause"],
                             "trigger": item["trigger"]})
        notes.append({"clause": item["clause"], "trigger": item["trigger"], "facts": item["facts"]})
    return notes, selected


def compile_saved(policy, raw):
    rows = [{"document_id": f"{policy['id']}-p{index:04d}", "chunk_text": clause}
            for index, clause in enumerate(policy["clauses"], 1)]
    proposals = []
    for rule in json.loads(raw)["rules"]:
        proposals.append({**rule, "evidence": [
            {"document_id": rows[index - 1]["document_id"], "quote": rows[index - 1]["chunk_text"]}
            for index in rule["evidence"]
        ]})
    rules = llm_policy_extractor(lambda _: {"rules": proposals})({"chunks": rows})
    _, clauses, ancestors, _ = _compile_rules(policy["id"], rules, rows)
    return clauses, ancestors


def all_worlds(policy):
    from itertools import product
    worlds = []
    reference = policy["reference"]
    for values in product((False, True), repeat=len(policy["facts"])):
        assignment = dict(zip(policy["facts"], values, strict=True))
        worlds.append({"id": world_id(policy["facts"], assignment), "facts": assignment,
                       "expected": reference(*values)})
    return worlds


def replay_policies():
    original = json.loads((ROOT / "pilot-results.json").read_text(encoding="utf-8"))
    retry = json.loads((ROOT / "pilot-format-retry-results.json").read_text(encoding="utf-8"))
    retry_by_id = {row["id"]: row for row in retry["cases"]}
    saved = []
    for row in original["cases"]:
        if row["compile_error"] is None:
            saved.append(row)
        else:
            saved.append(retry_by_id[row["id"]])
    return saved


def main():
    by_source = {slug: (slug, facts, text, reference) for slug, facts, text, reference in POLICIES}
    records = []
    for saved in replay_policies():
        slug, facts, text, reference = by_source[saved["id"]]
        policy = {"id": slug, "facts": facts, "clauses": text, "reference": reference}
        notes, chosen = boundary_worlds(policy)
        clauses, ancestors = compile_saved(policy, saved["draft"]["raw"])
        atoms = {atom for rule in clauses.values() for group in rule.groups for atom, _ in group}
        worlds = {row["id"]: row for row in all_worlds(policy)}
        screened = []
        for item in chosen:
            world = worlds[item["id"]]
            result = evaluate_policy(clauses, ancestors, scenario(world, atoms))
            screened.append({**item, "expected": world["expected"], "actual": result["decision"],
                             "agree": result["decision"] == world["expected"]})
        hidden = []
        chosen_ids = {item["id"] for item in chosen}
        for world in worlds.values():
            if world["id"] in chosen_ids:
                continue
            result = evaluate_policy(clauses, ancestors, scenario(world, atoms))
            if result["decision"] != world["expected"]:
                hidden.append({"id": world["id"], "expected": world["expected"], "actual": result["decision"]})
        records.append({
            "id": slug,
            "exceptions": notes,
            "screened": screened,
            "flagged": any(not row["agree"] for row in screened),
            "hidden_errors": hidden,
            "let_hidden_error_through": bool(hidden) and all(row["agree"] for row in screened),
        })
        print(slug, "flagged" if records[-1]["flagged"] else "passed",
              [(row["id"], row["side"], row["trigger"], row["actual"], row["expected"]) for row in screened],
              "hidden", len(hidden), flush=True)
    summary = {
        "budget": BUDGET,
        "drafts": len(records),
        "flagged_with_hidden_error": sum(1 for row in records if row["flagged"] and row["hidden_errors"]),
        "let_hidden_error_through": sum(1 for row in records if row["let_hidden_error_through"]),
        "no_hidden_error": sum(1 for row in records if not row["hidden_errors"]),
    }
    payload = {"procedure": Path(__file__).name, "summary": summary, "cases": records}
    (ROOT / "boundary-screen-results.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
