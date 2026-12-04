"""ChorusGraph subgraph for two CPU recovery passes around a prompt expansion."""
from time import perf_counter

from chorusgraph.core import END, START, Graph
from chorusgraph.core.node import dict_node_adapter

from cpu_llm.blueprint_claims import resolve_blueprint_claims
from cpu_llm.evidence_recovery import recover_retrieval
from cpu_llm.expanded_policy_prompt import assemble_expanded_policy_prompt
from cpu_llm.recursive_retrieval import run_recursive_retrieval


def run_staged_recovery(app, dispatch, question, options, initial, config, *, initial_ms=None):
    """The ordinary answer is computed before entering this subgraph."""
    def unresolved(result):
        return (result.get("answer_status") == "insufficient_evidence"
                and result.get("guard_decision") == "allow"
                and not any(result.get(key) for key in ("task_results", "access_error", "needs_clarification")))

    def passage_ids(result):
        return [row["document_id"] for row in result.get("passages") or [] if "document_id" in row]

    stages = [{"stage": "normal_answer", "status": initial.get("answer_status") or initial.get("status"),
               "elapsed_ms": initial_ms, "chunk_ids": passage_ids(initial),
               "audit_passed": initial.get("audit_passed"),
               "reply": (initial.get("reply") or {}).get("text")}]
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

    def second_pass(state):
        result = run_recursive_retrieval(app, dispatch, question, options, state["result"], config,
                                         retained_hits=retained, expanded=state["first_expanded"])
        receipt = result.get("recursive_retrieval")
        partial = state.get("reviewed_result") or {}
        if unresolved(result) and config.get("reviewed_plans"):
            expanded = assemble_expanded_policy_prompt(question, result)
            evaluated = resolve_blueprint_claims(app, question, config["reviewed_plans"],
                                                 caller=options.get("caller"), as_of=options.get("as_of"),
                                                 baseline=result, expanded=expanded)
            if evaluated.get("answer_status") == "partial":
                partial = evaluated
        if unresolved(result) and partial.get("answer_status") == "partial":
            result = {**result, **partial, "recursive_retrieval": receipt}
        return {"result": result, "second_recursive": receipt}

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
            else:
                key = "evidence_recovery" if name == "recovery" else "recursive_retrieval"
                receipt = result.get(key) or {}
                record.update(stop_reason=receipt.get("stop_reason"),
                              steps=receipt.get("steps", receipt.get("rounds", [])),
                              retained_chunk_ids=[hit["document_id"] for hit in retained])
            stages.append(record)
            return updates
        return node

    for name, fn in (("recovery", recover), ("recursive_first", first_pass),
                     ("expand", expand), ("reviewed_logic", evaluate_expanded),
                     ("recursive_second", second_pass)):
        graph.add_node(name, dict_node_adapter(traced(name, fn), hop=name))
    graph.add_edge(START, "recovery")
    for first, next_node in (("recovery", "recursive_first"), ("recursive_first", "expand")):
        graph.add_conditional_edges(first, lambda state: "continue" if unresolved(state["result"]) else "done",
                                    {"continue": next_node, "done": END})
    graph.add_edge("expand", "reviewed_logic")
    graph.add_edge("reviewed_logic", "recursive_second")
    graph.add_edge("recursive_second", END)
    state = graph.compile().invoke({"result": initial})
    return {**state["result"], "staged_recovery": {
        "first_recursive": state.get("first_recursive"), "second_recursive": state.get("second_recursive"),
        "expanded_between_passes": state.get("first_expanded") is not None,
        "stages": stages, "stop_reason": stages[-1].get("stop_reason") or "completed",
    }}
