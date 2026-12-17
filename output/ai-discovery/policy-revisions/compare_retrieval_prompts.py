"""Compare three retrieval-only system prompts on the seven frozen misses."""
import argparse
import json
from pathlib import Path
import urllib.request

from cpu_llm.pipeline import Appliance
from cpu_llm.query_rewrite import SYSTEM_PROMPT, propose_query

from evaluate_reviewed_policies import evaluate
from run_conditionalqa import text_line


ROOT = Path(__file__).resolve().parent
PROMPTS = {
    "paraphrase": (
        "Rewrite the user's question as one search query. Preserve the original meaning and every "
        "number, date, conditional and negative term. Do not answer. Return exactly {\"query\": \"...\"} "
        "or {\"query\": null} as JSON."
    ),
    "action_and_scope": SYSTEM_PROMPT,
    "decisive_clause": (
        SYSTEM_PROMPT + " Focus on words an authoritative clause would use to decide the request. "
        "Separate whether an action is possible from whether it is required, and a direct action "
        "from a formal application or appointment. For compound questions retain both actions. "
        "Preserve the direction, actor, timing, and the exact numbers of the case. A rewrite may "
        "seek an applicable exception but may not assert that one exists."
    ),
}
APPEND_PROMPT = (
    "Return JSON with exactly the key query. Its value is a short phrase containing only vocabulary "
    "to add to the user's search, or null if unsure. Do not repeat their scenario, numbers, dates or "
    "negation. Do not answer or change any case fact. Translate everyday actions into source language. "
    "For relative geography, distinguish sending abroad from receiving from abroad. Prefer the exact "
    "administrative action over a broader policy topic. For example, to stop an existing registration "
    "search for cancellation or deregistration. To avoid a new registration search for an exemption. "
    "If the facts do not distinguish actions, include search terms for both."
)


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def complete(system, question):
    payload = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": question}],
               "temperature": 0, "max_tokens": 350, "chat_template_kwargs": {"enable_thinking": False},
               "response_format": {"type": "json_object"}}
    request = urllib.request.Request("http://127.0.0.1:8096/v1/chat/completions", json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--append-only", action="store_true")
    args = parser.parse_args()
    prompts = {"append_terms": APPEND_PROMPT} if args.append_only else PROMPTS
    output = ROOT / ("policy-rewrite-append-results.json" if args.append_only else "policy-rewrite-prompt-results.json")
    baseline = read("weighted-policy-links-results.json")
    native = read("native-policy-probe-results.json")
    reviews = read("reviewed-policy-fixtures.json")
    questions = {row["id"]: row for row in read("conditionalqa-dev.json")}
    docs = {row["url"]: row["contents"] for row in read("conditionalqa-documents.json")}
    results = []
    with Appliance(namespace=native["namespace"], state_dir=ROOT / "state") as app:
        for case in baseline["cases"]:
            if case["methods"]["weighted"]["decision"] == case["expected"]:
                continue
            cid = case["id"]
            source = questions[cid]
            scope = {native["sources"][source["url"]] + "-p"}
            question = f"{source['question']} {source['scenario']}"
            review = reviews[cid]
            quotes = [text_line(docs[source["url"]][i - 1]) for i in review["lines"]]
            rows, _ = app.index.strict_source_rows(scope)
            by_id = {row["document_id"]: row for row in rows}
            seed_ids = case["methods"]["top5"]["chunk_ids"]
            old_ids = case["methods"]["weighted"]["chunk_ids"]
            options = {}
            for name, system in prompts.items():
                captured = {}

                def rewrite(_, text):
                    captured["provider_output"] = complete(system, text)
                    if args.append_only:
                        term = json.loads(captured["provider_output"])["query"]
                        if not isinstance(term, str) or not term.strip():
                            return '{"query":null}'
                        return json.dumps({"query": f"{text} Search terms: {term.strip()}"})
                    return captured["provider_output"]

                variant = propose_query(rewrite, question)
                alternate = []
                if variant and app.guard.check(variant).decision == "allow":
                    alternate = app.index.search_allowed(variant, scope, top_k=5)
                ids = list(dict.fromkeys([*seed_ids, *(hit["document_id"] for hit in alternate), *old_ids]))[:10]
                chunks = [by_id[key] for key in ids]
                decision = evaluate(cid, source["question"], review, quotes, chunks, scope)
                options[name] = {
                    **captured, "variant": variant, "ids": ids, "decision": decision["decision"],
                    "covered_spans": sum(any(quote in row["chunk_text"] for row in chunks) for quote in quotes),
                }
            results.append({"id": cid, "question": question, "expected": case["expected"],
                            "reviewed_spans": len(quotes), "baseline_spans": sum(
                                any(quote in by_id[key]["chunk_text"] for key in old_ids) for quote in quotes),
                            "options": options})
            output.write_text(json.dumps({"model": "Qwen3-4B Q4_K_M", "prompts": prompts, "cases": results},
                                         indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(cid, {name: row["decision"] for name, row in options.items()}, flush=True)
    summary = {
        name: {
            "usable_queries": sum(case["options"][name]["variant"] is not None for case in results),
            "label_matches": sum(case["options"][name]["decision"] == case["expected"] for case in results),
            "covered_spans": sum(case["options"][name]["covered_spans"] for case in results),
        }
        for name in prompts
    }
    output.write_text(json.dumps({"model": "Qwen3-4B Q4_K_M", "prompts": prompts,
                                  "cases": results, "summary": summary}, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
