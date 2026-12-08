"""Compare equal-budget evidence retrieval with frozen reviewed policy rules."""
from collections import Counter
import json
import math
from pathlib import Path
import re

from cpu_llm.documents import SourceDocument, chunks_for
from cpu_llm.pipeline import Appliance
from cpu_llm.policy_links import expand_links

from evaluate_reviewed_policies import evaluate
from native_policy_probe import blocks
from run_conditionalqa import text_line


ROOT = Path(__file__).resolve().parent
BUDGET = 10
WORDS = re.compile(r"[a-z]{4,}")
HEADING = re.compile(r"^<h([1-6])\b", re.I)


def read(filename):
    return json.loads((ROOT / filename).read_text(encoding="utf-8"))


def source_graph(lines, catalog):
    """Build provisional navigation links from headings and lexical overlap."""
    headings = {text_line(line): int(match[1]) for line in lines if (match := HEADING.match(line))}
    sections = {}
    stack = {}
    word_sets = {}
    for row in catalog:
        key, text = row["document_id"], row["chunk_text"]
        active = {tuple(stack.items())} if stack else set()
        for line in text.splitlines():
            if line in headings:
                level = headings[line]
                stack = {k: v for k, v in stack.items() if k < level}
                stack[level] = line
                active.add(tuple(stack.items()))
        sections[key] = active
        word_sets[key] = set(WORDS.findall(text.casefold()))
    frequencies = Counter(word for tokens in word_sets.values() for word in tokens)
    weighted = {key: {word: math.log1p(len(catalog) / frequencies[word]) for word in tokens}
                for key, tokens in word_sets.items()}
    result = []
    for src, terms in weighted.items():
        candidates = []
        for dst, other in weighted.items():
            if src == dst:
                continue
            common = terms.keys() & other.keys()
            same_section = bool(sections[src] & sections[dst])
            if not common and not same_section:
                continue
            jaccard = sum(terms[word] for word in common) / sum(
                (terms | other).values()) if terms or other else 0
            score = 0.65 + 0.35 * jaccard if same_section else 0.6 * jaccard
            kind = "same_section" if same_section else "shared_policy_terms"
            if score > 0:
                candidates.append({"from": src, "to": dst, "relation": kind, "retrieval_weight": score})
        result.extend(sorted(candidates, key=lambda link: (-link["retrieval_weight"], link["to"]))[:8])
    return result


def main():
    subjects = read("native-policy-probe-results.json")
    reviews = read("reviewed-policy-fixtures.json")
    questions = {row["id"]: row for row in read("conditionalqa-dev.json")}
    docs = {row["url"]: row["contents"] for row in read("conditionalqa-documents.json")}
    results = []
    with Appliance(namespace=subjects["namespace"], state_dir=ROOT / "state") as app:
        for case in subjects["cases"]:
            cid = case["id"]
            question = questions[cid]
            source = subjects["sources"][case["policy"]]
            scope = {source + "-p"}
            lines = docs[case["policy"]]
            catalog = [dict(document_id=key, chunk_text=text)
                       for key, text in chunks_for(SourceDocument(source, tuple(blocks(lines))))]
            by_id = {row["document_id"]: row for row in catalog}
            seeds = [hit["document_id"] for hit in case["dense"]]
            for hit in case["dense"]:
                if by_id[hit["document_id"]]["chunk_text"] != hit["chunk_text"]:
                    raise ValueError("Frozen seed differs from the archived document.")
            reviewed = reviews[cid]
            quotes = [text_line(lines[n - 1]) for n in reviewed["lines"]]
            sequential = [
                {"from": src["document_id"], "to": dst["document_id"], "relation": "adjacent",
                 "retrieval_weight": 1.0}
                for left, right in zip(catalog, catalog[1:])
                for src, dst in ((left, right), (right, left))
            ]
            expansions = {
                "neighbors": expand_links(seeds, sequential, allowed=by_id, budget=BUDGET),
                "weighted": expand_links(seeds, source_graph(lines, catalog), allowed=by_id, budget=BUDGET),
            }
            dense = app.index.search_allowed(f"{question['question']} {question['scenario']}", scope, top_k=BUDGET)
            options = {"top5": case["dense"], "vector_top10": dense, "full_document": catalog,
                       **{key: [by_id[chunk] for chunk in value["ids"]] for key, value in expansions.items()}}
            row = {"id": cid, "expected": case["expected"], "expansions": expansions, "methods": {}}
            for method, chunks in options.items():
                decision = evaluate(cid, question["question"], reviewed, quotes, chunks, scope)
                row["methods"][method] = {"chunk_ids": [item["document_id"] for item in chunks], **decision}
            results.append(row)
            print(cid, row["methods"]["weighted"]["decision"], flush=True)
    stats = {}
    for method in results[0]["methods"]:
        stats[method] = {
            "correct": sum(case["methods"][method]["decision"] == case["expected"] for case in results),
            "missing_reviewed_evidence": sum(case["methods"][method].get("reason") == "reviewed_source_span_missing"
                                             for case in results),
            "chunks": sum(len(case["methods"][method]["chunk_ids"]) for case in results),
        }
    (ROOT / "weighted-policy-links-results.json").write_text(
        json.dumps({"budget": BUDGET, "summary": stats, "cases": results}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
