"""Prove the typed partial path on dev-119 with a correctly scoped claim plan.

Unlike vat-typed-blueprint-live.py (which published the home-installed-aid
"a friend can pay" clause and scoped a plan to a "qualifying mobility aid",
so the vehicle question is correctly rejected with object_mismatch), this
script publishes the own-use disabled-relief clause (packet chunk #009) and
authors a plan whose object matches the vehicle question. It also adds a
second, unsupported "reclaim already-paid VAT" plan to show the supported
part is surfaced while the unresolved part is withheld.

Run from output/ai-discovery/policy-revisions/ so benchmark_weighted_links
(ROOT, read) is importable, matching the sibling live scripts.
"""
import json

from benchmark_weighted_links import ROOT, read
from cpu_llm.pipeline import Appliance
from cpu_llm.policy_ingestion import llm_policy_extractor


def main():
    source = read("vat-keyword-evidence-substitution.json")
    question = source["original_question"]

    # The own-use clause (#009) lives in approved-policy-14-p0001.
    hit = next(row for kw in source["keyword_results"].values()
               for row in kw["hits"] if row["chunk_id"] == "approved-policy-14-p0001")
    own_use = next(line for line in hit["text"].splitlines()
                   if "do not have to pay VAT on certain goods" in line)

    day = "2026-12-03"
    fact = "the vehicle is an eligible good for her own disabled use"
    topic = "vat relief for a disabled persons own use"  # _TOPIC: [a-z][a-z0-9 -]{0,79}
    with Appliance(namespace="vat-dev119-ownuse-proof",
                   state_dir=ROOT / "vat-dev119-ownuse-proof-state") as app:
        app.catalog_chunks([("vat-p0001", hit["text"])])
        excerpt = {"document_id": "vat-p0001", "quote": own_use}
        draft = app.draft_policy(
            "vat", topic,
            llm_policy_extractor(lambda _: {"rules": [{
                "id": "own-use-relief", "outcome": "allow", "overrides": None,
                "conditions": [[{"fact": fact, "value": True}]],
                "evidence": [excerpt]}]}),
            effective_from=day)
        app.publish_policy(draft, approval_sha256=draft["approval_sha256"])

        common = {"action": "claim back", "object": "mobility vehicle",
                  "polarity": "positive", "scope": {"actor": "my mother"},
                  "source": "vat", "effective_on": day}
        supported = {**common, "id": "Own-use VAT relief", "topic": topic,
                     "approval_sha256": draft["approval_sha256"],
                     "rule_ids": ["own-use-relief"], "assumptions": [fact]}
        # No publication exists for this topic -> stays unresolved even though
        # its applicability (object/actor/polarity) matches the question.
        reclaim = {**common, "id": "Reclaim already-paid VAT",
                   "topic": "refund of vat already paid",
                   "approval_sha256": "0" * 64, "rule_ids": ["refund-rule"],
                   "assumptions": []}

        result = app.answer_reviewed_blueprint(question, [supported, reclaim])

    out = ROOT / "vat-dev119-ownuse-proof-result.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n",
                   encoding="utf-8")
    print("answer_status:", result.get("answer_status"), flush=True)
    print("claim_matches:", result.get("claim_matches"), flush=True)
    print("reply:", result.get("reply", {}).get("text"), flush=True)
    print("evidence:", [(e.get("document_id"), e.get("quote"))
                        for e in result.get("answer_evidence") or []], flush=True)


if __name__ == "__main__":
    main()
