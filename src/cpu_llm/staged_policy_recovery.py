"""ChorusGraph subgraph for two CPU recovery passes around a prompt expansion."""
from time import perf_counter

from chorusgraph.core import END, START, Graph
from chorusgraph.core.node import dict_node_adapter

from cpu_llm.access import SourceForbidden
from cpu_llm.blueprint_claims import resolve_blueprint_claims
from cpu_llm.evidence_recovery import recover_retrieval
from cpu_llm.expanded_policy_prompt import assemble_expanded_policy_prompt
from cpu_llm.policy_gap_resolver import resolve_policy_gaps
from cpu_llm.policy_clarification import policy_clarification
from cpu_llm.policy_node import PolicyApprovalMissing, PolicyFormatError, PostgresError
from cpu_llm.recursive_retrieval import run_recursive_retrieval
from cpu_llm.recovery_priority import prioritize_recovery

def run_staged_recovery(app, dispatch, question, options, initial, config, *, initial_ms=None):
    """The ordinary answer is computed before entering this subgraph."""
    def unresolved(result):
        return (result.get("answer_status") == "insufficient_evidence"
                and result.get("guard_decision") == "allow"
                and not any(result.get(key) for key in ("task_results", "access_error", "needs_clarification")))

    def passage_ids(result):
        return [row["document_id"] for row in result.get("passages") or [] if "document_id" in row]

    def add_clarification(result):
        gaps = prioritize_recovery(result.get("policy_gaps", []), config["action_statistics"])
        step = policy_clarification(gaps, config.get("reviewed_plans") or [])
        updated = {**result, "policy_clarification": step}
        if step["status"] == "ask_case_fact":
            reply = result.get("reply") or {}
            body = reply.get("text") or ""
            old_question = (result.get("policy_clarification") or {}).get("question")
            if old_question:
                body = body.removesuffix("\n" + old_question)
            text = "\n".join(filter(None, [body, step["question"]]))
            updated["reply"] = {**reply, "text": text, "body": text}
        return updated, step

    stages = [{"stage": "normal_answer", "status": initial.get("answer_status") or initial.get("status"),
               "elapsed_ms": initial_ms, "chunk_ids": passage_ids(initial),
               "audit_passed": initial.get("audit_passed"),
               "reply": (initial.get("reply") or {}).get("text")}]
    if initial.get("answer_status") == "partial" and initial.get("guard_decision") == "allow":
        result, step = add_clarification(initial)
        stages.append({"stage": "clarify", **step})
        return {**result, "staged_recovery": {"stages": stages, "expanded_between_passes": False,
                                             "stop_reason": step["status"]}}
    if not unresolved(initial):
        return {**initial, "staged_recovery": {"stages": stages, "expanded_between_passes": False,
                                              "stop_reason": "normal_answer_did_not_enter_recovery"}}

    config = {**config, "model": False, "trace": True}
    retained = []
    graph = Graph()

    def recover(state):
        result = recover_retrieval(app, dispatch, question, None, options, state["result"], config)
        return {"result": result}

    def first_pass(state):
        result = run_recursive_retrieval(app, dispatch, question, options, state["result"], config,
                                         retained_hits=retained)
        return {"result": result, "first_recursive": result.get("recursive_retrieval")}

    def expand(state):
        return {"first_expanded": assemble_expanded_policy_prompt(question, state["result"])}

    def evaluate_expanded(state):
        plans = config.get("reviewed_plans")
        if not plans:
            return {"reviewed_logic": {"status": "skipped", "reason": "no_reviewed_plans"}}
        evaluated = resolve_blueprint_claims(app, question, plans, caller=options.get("caller"),
                                             as_of=options.get("as_of"), baseline=state["result"],
                                             expanded=state["first_expanded"])
        return {"reviewed_result": evaluated, "reviewed_logic": {
            "status": evaluated.get("answer_status"), "matches": evaluated.get("claim_matches", []),
            "claims": [{"id": item["id"], "status": item["status"]}
                       for item in evaluated.get("reviewed_claims", [])],
        }}

    def check_boolean_branches(state):
        gaps = resolve_policy_gaps(config.get("reviewed_plans") or [], state.get("reviewed_result") or {})
        gaps = prioritize_recovery(gaps, config["action_statistics"])
        facts = [gap for gap in gaps if gap["kind"] == "case_fact"]
        return {"claim_gaps": gaps, "boolean_branches": {
            "status": "requires_confirmation" if facts else "no_decisive_unknowns",
            "case_facts": facts,
        }}

    def expand_partial(state):
        partial = state.get("reviewed_result") or {}
        if partial.get("answer_status") != "partial":
            return {"partial_expansion": {"status": "skipped", "reason": "no_verified_partial"}}
        prepared = assemble_expanded_policy_prompt(question, partial)
        return {"second_expanded": prepared, "partial_expansion": {
            "status": "expanded",
            "verified_claim_ids": [claim["id"] for claim in prepared["payload"]["verified_partial"]],
            "open_claim_ids": [gap["claim_id"] for gap in state.get("claim_gaps", [])],
            "chunk_ids": [row["chunk_id"] for row in prepared["payload"]["retrieved_passages"]],
        }}

    def find_linked_rules(state):
        if not config["typed_rule_links"]:
            return {"rule_links": {"status": "skipped", "reason": "disabled"}}
        plans = {plan["id"]: plan for plan in config.get("reviewed_plans") or []}
        paths, excerpts = [], {}
        for gap in [item for item in state.get("claim_gaps", []) if item["kind"] == "rule_or_evidence"][:3]:
            plan = plans[gap["claim_id"]]
            try:
                result = app.retrieve_policy_rules(
                    plan["source"], plan["topic"], plan["effective_on"], gap["query"],
                    as_of=options.get("as_of"), caller=options.get("caller"), top_k=2, budget=5,
                    relations={"requires", "overrides", "has_exception", "applies_to"},
                )
            except (PolicyApprovalMissing, PolicyFormatError, PostgresError, SourceForbidden, RuntimeError) as error:
                paths.append({"claim_id": gap["claim_id"], "status": type(error).__name__})
                continue
            if result["publication"]["approval_sha256"] != plan["approval_sha256"]:
                paths.append({"claim_id": gap["claim_id"], "status": "publication_mismatch"})
                continue
            paths.append({"claim_id": gap["claim_id"], "status": "searched", "edges": result["expansions"]})
            for edge in result["expansions"]:
                for proof in result["evidence"][edge["to"]]:
                    excerpts.setdefault(proof["document_id"], []).append(proof["quote"])
        passages = [{"chunk_id": key, "excerpt": "\n".join(dict.fromkeys(quotes))}
                    for key, quotes in excerpts.items()]
        status = ("linked_evidence" if passages else "no_links_found"
                  if any(path["status"] == "searched" for path in paths)
                  else "no_search_completed" if paths else "no_claim_gaps")
        return {"linked_passages": passages, "rule_links": {"status": status, "paths": paths}}

    def second_pass(state):
        partial = state.get("reviewed_result") or {}
        gaps = state.get("claim_gaps", [])
        initial = state["result"]
        expanded = state.get("second_expanded") or state["first_expanded"]
        if linked := state.get("linked_passages"):
            recursion = initial.get("recursive_retrieval") or {}
            initial = {**initial, "recursive_retrieval": {**recursion, "returned_evidence": [
                *(recursion.get("returned_evidence") or []), *linked,
            ]}}
            context = {**initial, **partial, "recursive_retrieval": initial["recursive_retrieval"]}
            expanded = assemble_expanded_policy_prompt(question, context)
        result = run_recursive_retrieval(app, dispatch, question, options, initial, config,
                                         retained_hits=retained, expanded=expanded,
                                         claim_gaps=gaps or None)
        receipt = result.get("recursive_retrieval")
        if unresolved(result) and config.get("reviewed_plans"):
            expanded = assemble_expanded_policy_prompt(question, result)
            evaluated = resolve_blueprint_claims(app, question, config["reviewed_plans"],
                                                 caller=options.get("caller"), as_of=options.get("as_of"),
                                                 baseline=result, expanded=expanded)
            if evaluated.get("answer_status") == "partial":
                partial = evaluated
        if unresolved(result) and partial.get("answer_status") == "partial":
            result = {**result, **partial, "recursive_retrieval": receipt}
        elif unresolved(result) and partial.get("policy_gaps"):
            result = {**result, "policy_gaps": partial["policy_gaps"],
                      "reviewed_claims": partial.get("reviewed_claims", [])}
        return {"result": result, "second_recursive": receipt, "claim_gaps": gaps}

    def clarify(state):
        result = state["result"]
        if result.get("answer_status") not in {"partial", "insufficient_evidence"}:
            return {"clarification_step": {"status": "skipped", "reason": "request_resolved"}}
        result, step = add_clarification(result)
        return {"result": result, "clarification_step": step}

    def traced(name, execute):
        def node(state):
            started = perf_counter()
            updates = execute(state)
            result = updates.get("result", state["result"])
            record = {
                "stage": name, "status": result.get("answer_status"),
                "elapsed_ms": round((perf_counter() - started) * 1000, 2),
            }
            if name == "expand":
                payload = updates["first_expanded"]["payload"]
                record.update(chunk_ids=[row["chunk_id"] for row in payload["retrieved_passages"]],
                              blueprint_available=payload["grammar_blueprint"] is not None,
                              reviewed_claim_ids=[claim["id"] for claim in payload["reviewed_claims"]])
            elif name == "reviewed_logic":
                record.update(updates["reviewed_logic"])
            elif name == "boolean_branches":
                record.update(updates["boolean_branches"])
            elif name == "typed_rule_links":
                record.update(updates["rule_links"])
            elif name == "expand_partial":
                record.update(updates["partial_expansion"])
            elif name == "clarify":
                record.update(updates["clarification_step"])
            else:
                key = "evidence_recovery" if name == "recovery" else "recursive_retrieval"
                receipt = result.get(key) or {}
                record.update(stop_reason=receipt.get("stop_reason"),
                              steps=receipt.get("steps", receipt.get("rounds", [])),
                              retained_chunk_ids=[hit["document_id"] for hit in retained])
                if name == "recursive_second":
                    record["claim_gaps"] = updates["claim_gaps"]
            stages.append(record)
            return updates
        return node

    for name, fn in (("recovery", recover), ("recursive_first", first_pass),
                     ("expand", expand), ("reviewed_logic", evaluate_expanded),
                     ("boolean_branches", check_boolean_branches),
                     ("typed_rule_links", find_linked_rules),
                     ("expand_partial", expand_partial),
                     ("recursive_second", second_pass), ("clarify", clarify)):
        graph.add_node(name, dict_node_adapter(traced(name, fn), hop=name))
    graph.add_edge(START, "recovery")
    for first, next_node in (("recovery", "recursive_first"), ("recursive_first", "expand")):
        graph.add_conditional_edges(first, lambda state: "continue" if unresolved(state["result"]) else "done",
                                    {"continue": next_node, "done": END})
    graph.add_edge("expand", "reviewed_logic")
    graph.add_edge("reviewed_logic", "boolean_branches")
    graph.add_edge("boolean_branches", "typed_rule_links")
    graph.add_edge("typed_rule_links", "expand_partial")
    graph.add_edge("expand_partial", "recursive_second")
    graph.add_edge("recursive_second", "clarify")
    graph.add_edge("clarify", END)
    state = graph.compile().invoke({"result": initial})
    return {**state["result"], "staged_recovery": {
        "first_recursive": state.get("first_recursive"), "second_recursive": state.get("second_recursive"),
        "expanded_between_passes": state.get("first_expanded") is not None,
        "claim_gaps": state.get("claim_gaps", []),
        "stages": stages, "stop_reason": next((row["stop_reason"] for row in reversed(stages)
                                               if row.get("stop_reason")), "completed"),
    }}
