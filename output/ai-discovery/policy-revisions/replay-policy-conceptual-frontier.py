"""Run one frozen 24-case replay with approved claim plans for three misses."""
import json
import asyncio
from compare_retrieval_prompts import complete
from cpu_llm.access import CallerContext
from cpu_llm.compound.discovery.reasoning_panel import reason_about
from cpu_llm.grammar_logic import build_blueprint
from cpu_llm.query_dictionary import interpret_prompt
from cpu_llm.reasoning_recovery import dense_encoder
from uuid import uuid4

from benchmark_weighted_links import ROOT, read
from cpu_llm.evidence_recovery import validate_recovery
from cpu_llm.pipeline import Appliance
from cpu_llm.policy_ingestion import llm_policy_extractor
from cpu_llm.staged_policy_recovery import run_staged_recovery
from evaluate_reviewed_policies import evaluate
from run_conditionalqa import text_line

DATE = "2026-12-04"
EVIDENCE_GAP_PROBES = {
    "dev-119": "I have the purchase receipt. It lists the vehicle and the VAT charged.",
    "dev-216": "The gift is worth £40. It is still being sent from the UK to South Africa.",
    "dev-86": "I want to start with the unpaid overtime. I have records of the hours I worked.",
}
CLAIMS = {
    "dev-28": [
        ("Direct account handover", "direct account handover", "pass", "property and affairs deputy", "I",
         "approved-policy-2-p0009", "You cannot hand over management of the account", "deny", None),
        ("Court-appointed replacement", "court appointed replacement", "pass", "property and affairs deputy", "I",
         "approved-policy-2-p0009", "You cannot hand over management of the account", "allow",
         ("court appointment confirmed", "application to manage the account submitted")),
    ],
    "dev-86": [
        ("Email as evidence of terms", "offer letter as evidence", "use", "email as evidence", "I",
         "approved-policy-4-p0002", "in an offer letter from the employer", "allow",
         "the email records terms offered by the employer"),
    ],
    "dev-119": [
        ("Conditional own-use VAT relief", "own use vat relief", "claim back", "mobility vehicle", "my mother",
         "approved-policy-14-p0001", "You do not have to pay VAT on certain goods", "allow",
         "the vehicle is an eligible good for her own use"),
    ],
}


def plans_for(cid, catalog, reviewed):
    specs = CLAIMS.get(cid, ())
    if not specs:
        return []
    ids = dict.fromkeys(spec[5] for spec in specs)
    reviewed.catalog_chunks([(key, catalog[key]["chunk_text"]) for key in ids])
    plans = []
    for name, topic, action, obj, actor, key, prefix, outcome, condition in specs:
        quote = next(line.strip() for line in catalog[key]["chunk_text"].splitlines() if line.strip().startswith(prefix))
        facts = list(condition) if isinstance(condition, tuple) else [condition] if condition else []
        rule = {"id": "reviewed", "outcome": outcome, "overrides": None,
                "conditions": [[{"fact": fact, "value": True} for fact in facts]],
                "evidence": [{"document_id": key, "quote": quote}]}
        source = key.rsplit("-p", 1)[0]
        draft = reviewed.draft_policy(source, topic, llm_policy_extractor(lambda _: {"rules": [rule]}),
                                      effective_from=DATE)
        reviewed.publish_policy(draft, approval_sha256=draft["approval_sha256"])
        plans.append({"id": name, "topic": topic, "action": action, "object": obj,
                      "source": source, "effective_on": DATE, "scope": {"actor": actor},
                      "polarity": "positive", "approval_sha256": draft["approval_sha256"],
                      "rule_ids": ["reviewed"], "assumptions": [] if name == "Court-appointed replacement" else facts,
                      "fact_questions": {
                          "court appointment confirmed": "Has the Court of Protection appointed your brother as the replacement deputy?",
                          "application to manage the account submitted": "Has your brother applied to the Court Funds Office to manage the account?",
                      } if name == "Court-appointed replacement" else {}})
    if cid in {"dev-119", "dev-86"}:
        source = plans[0]
        topic = "post purchase vat refund" if cid == "dev-119" else "compensation for termination and underpayment"
        search = "post-purchase VAT refund on a mobility vehicle" if cid == "dev-119" else "employment compensation for early termination unpaid overtime and refused leave"
        plans.append({**source, "id": topic, "topic": topic, "search_hint": search,
                      "approval_sha256": "0" * 64, "rule_ids": ["missing-rule"], "assumptions": []})
    return plans


def main():
    frozen = read("policy-24-fresh-regression.json")
    native = read("native-policy-probe-results.json")
    questions = {case["id"]: case for case in read("conditionalqa-dev.json")}
    docs = {row["url"]: row["contents"] for row in read("conditionalqa-documents.json")}
    reviews = read("reviewed-policy-fixtures.json")
    results = []
    name = "policy-claim-replay-" + uuid4().hex[:8]
    with (Appliance(namespace=native["namespace"], state_dir=ROOT/"state") as app,
          Appliance(namespace=name, state_dir=ROOT/name) as reviewed):
        # The reviewed appliance stores copies of the exact frozen chunks only.
        # Its publication registry is isolated from the benchmark index.
        app.evaluate_policy_claims = lambda claims, **_: reviewed.evaluate_policy_claims(claims)
        app.retrieve_policy_rules = lambda *args, **kwargs: reviewed.retrieve_policy_rules(
            *args, **{key: value for key, value in kwargs.items() if key != "as_of"})
        for case in frozen["cases"]:
            cid = case["id"]
            q = questions[cid]
            message = f'{q["question"]} {q["scenario"]}'
            scope = frozenset({native["sources"][q["url"]] + "-p"})
            rows, snapshot = app.index.strict_source_rows(scope, as_of=case["snapshot"])
            catalog = {row["document_id"]: row for row in rows}
            plans = plans_for(cid, catalog, reviewed)
            review = reviews[cid]
            quotes = [text_line(docs[q["url"]][line-1]) for line in review["lines"]]
            seeds = case["dictionary"]["chunk_ids"]

            def judge(keys):
                hits = [catalog[key] for key in keys]
                outcome = evaluate(cid, q["question"], review, quotes, hits, scope)
                status = "insufficient_evidence" if outcome["decision"] == "insufficient" else "answered"
                return {"answer_status": status, "guard_decision": "allow", "passages": hits,
                        "reviewed": outcome, "reply": {"text": outcome.get("reason", outcome["decision"])},
                        "audit_passed": status == "answered", "answer_evidence": outcome.get("evidence", [])}

            def dispatch(_, original, __, options):
                assert original.startswith(message) and options["as_of"] == snapshot
                hint = options["_retrieval_hint"]
                terms = hint if isinstance(hint, tuple) else (hint,)
                scores = {}
                for term in terms:
                    for rank, hit in enumerate(app.index.search_allowed(term, scope, top_k=5, as_of=snapshot), 1):
                        key = hit["document_id"]
                        scores[key] = scores.get(key, 0) + 1 / (60 + rank)
                keys = list(dict.fromkeys(seeds[:5] + sorted(scores, key=scores.get, reverse=True) + seeds[5:]))[:10]
                retained = options.get("_retained_hits")
                if retained is not None:
                    keys = list(dict.fromkeys([row["document_id"] for row in retained] + keys))[:15]
                    retained[:] = [catalog[key] for key in keys[:10]]
                return judge(keys)

            baseline = judge(seeds)
            config = validate_recovery({"staged": True, "trace": True, "reviewed_plans": plans, "typed_rule_links": True})
            result = run_staged_recovery(app, dispatch, message, {"as_of": snapshot}, baseline, config)
            reasoning = None
            if baseline["reviewed"]["decision"] != case["expected"]:
                blueprint = build_blueprint(message, interpret_prompt(message)["phrase_masks"])
                if blueprint:
                    frame = (blueprint["subject"], blueprint["action_meaning"], blueprint["object"])
                    frame_kind = "grammar_blueprint"
                else:
                    frame = ("request in this scenario", "requires a ruling on", q["question"])
                    frame_kind = "unparsed_question"
                # A question frame is not a source-backed claim. Do not attach nearby text as proof.
                reasoning = reason_about(*frame, rows=result.get("passages") or [],
                                         encode=dense_encoder(app.index.pipeline))
                reasoning.update(frame=frame, frame_kind=frame_kind,
                                 evidence_ids=[p["document_id"] for p in result.get("passages") or []])
                assert len(reasoning["nodes"]) == 18 and not reasoning["index_write"]
            fallback = None
            follow_up = None
            if result["answer_status"] == "partial":
                scoped = CallerContext.make(app.tenant_id, "benchmark-partial", scope)
                normal_ask = app.ask
                # The staged adapter above is the frozen benchmark seed for the public fallback.
                app.ask = lambda submitted, **kwargs: result if submitted == message else normal_ask(submitted, **kwargs)
                try:
                    fallback = asyncio.run(app.suggest_policy_fallback(
                        message, None, plans=plans, caller=scoped, as_of=snapshot))
                finally:
                    app.ask = normal_ask
            if cid == "dev-28":
                plan_id = "Court-appointed replacement"
                assert result["policy_clarification"]["fact"] == "court appointment confirmed"
                normal_ask = app.ask
                app.ask = lambda submitted, **kwargs: baseline if submitted == message else normal_ask(submitted, **kwargs)
                try:
                    follow_up = {
                        label: app.resume_policy_gap(message, plans, {plan_id: facts},
                                                     caller=scoped, as_of=snapshot)
                        for label, facts in {
                            "appointed": {"court appointment confirmed": True},
                            "appointed_and_applied": {"court appointment confirmed": True,
                                                      "application to manage the account submitted": True},
                            "not_appointed": {"court appointment confirmed": False},
                        }.items()
                    }
                finally:
                    app.ask = normal_ask
                assert follow_up["appointed"]["policy_clarification"]["fact"] == "application to manage the account submitted"
                assert follow_up["appointed_and_applied"]["reviewed_claims_complete"]
                assert [claim["policy"]["decision"] for claim in
                        follow_up["appointed_and_applied"]["reviewed_claims"]] == ["deny", "allow"]
                assert not follow_up["not_appointed"]["reviewed_claims_complete"]
            evidence_gap_probe = None
            if extra := EVIDENCE_GAP_PROBES.get(cid):
                probed = run_staged_recovery(app, dispatch, f"{message}\n{extra}", {"as_of": snapshot}, baseline, config)
                assert probed["answer_status"] == result["answer_status"]
                assert probed["policy_clarification"]["status"] != "ask_case_fact"
                evidence_gap_probe = {
                    "user_turn": extra, "status": probed["answer_status"], "reply": probed["reply"]["text"],
                    "clarification": probed["policy_clarification"], "trace": probed["staged_recovery"],
                }
            frontier_caller = CallerContext.make(app.tenant_id, "conceptual-frontier-replay", scope)
            frontier = app.conceptual_frontier(q["question"], caller=frontier_caller, as_of=snapshot)
            assert all(row["claim_status"] == "UNVERIFIED_HYPOTHESIS" for row in frontier["candidates"])
            assert not frontier["index_write"]
            results.append({"id": cid, "expected": case["expected"], "baseline": baseline["reviewed"]["decision"],
                            "full_decision": result["reviewed"]["decision"], "status": result["answer_status"],
                            "claims": result.get("reviewed_claims", []), "reply": result["reply"]["text"],
                            "question": q["question"], "scenario": q["scenario"],
                            "trace": result.get("staged_recovery"), "full_partial_fallback": fallback,
                            "conceptual_frontier": frontier, "reasoning_panel": reasoning, "follow_up": follow_up,
                            "evidence_gap_probe": evidence_gap_probe})
            print(cid, result["answer_status"], [item["status"] for item in result.get("reviewed_claims", [])], flush=True)
    summary = {"cases": len(results), "full_label_matches": sum(r["full_decision"] == r["expected"] for r in results),
               "regressions": [r["id"] for r in results if r["baseline"] == r["expected"] != r["full_decision"]],
               "verified_partial_cases": [r["id"] for r in results if r["status"] == "partial"]}
    summary["partial_fallbacks"] = {r["id"]: {
        "llm_status": r["full_partial_fallback"]["fallback"]["status"],
        "final_verified_status": r["full_partial_fallback"]["prepared"]["payload"]["status"],
        "vector": next(s for s in r["full_partial_fallback"]["stages"] if s["stage"] == "vector_retry"),
    } for r in results if r["full_partial_fallback"]}
    summary["conceptual_frontier"] = {
        "cases": len(results),
        "candidates": sum(len(r["conceptual_frontier"]["candidates"]) for r in results),
        "cases_with_candidates": [r["id"] for r in results if r["conceptual_frontier"]["candidates"]],
        "stops": {r["id"]: r["conceptual_frontier"]["stop_reason"] for r in results},
    }
    summary["panel_cases"] = [r["id"] for r in results if r["reasoning_panel"]]
    (ROOT/"policy-24-reasoning-panel.json").write_text(
        json.dumps({"summary": summary, "cases": results}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
